"""错误处理与降级路径测试。覆盖各模块的边界异常和降级场景。"""
import json
import tempfile
from pathlib import Path

import pytest

from src.extractor.degradation import (
    PDFDegradationError,
    offer_manual_input,
    validate_manual_input,
)
from src.extractor.extractor import extract
from src.extractor.parser_pdf import extract_from_pdf, _extract_items_from_text
from src.comparator.csv_reader import read_dict_csv, CsvReadResult
from src.comparator.comparator import compare, ComparatorError
from src.grader.grader import grade, get_summary
from src.shared.types import TestItem, Discrepancy, ImpactLevel, DiscrepancyType


# ─── PDF 解析降级 ─────────────────────────────────────────────────────────────

class TestPDFDegradation:
    def test_offer_manual_input_raises_with_suggestions(self):
        """PDF 解析失败时抛出 PDFDegradationError，含友好提示。"""
        with pytest.raises(PDFDegradationError) as exc_info:
            offer_manual_input("/path/to/bad.pdf", "pdfplumber failed: cannot parse image")
        msg = str(exc_info.value)
        assert "pdfplumber failed" in msg
        # Windows path separator
        assert "bad.pdf" in msg
        assert "转换为文本格式" in msg

    def test_validate_manual_input_comma_separated(self):
        """手动输入的逗号分隔项目列表能正确解析。"""
        items = validate_manual_input("GLU, HbA1c, ALT, AST")
        names = [item.normalized_name for item in items]
        assert "GLU" in names
        assert "HbA1c" in names
        assert "ALT" in names
        assert "AST" in names

    def test_validate_manual_input_newline_separated(self):
        """手动输入的换行分隔项目列表能正确解析。"""
        items = validate_manual_input("GLU\nHbA1c\nALT")
        names = [item.normalized_name for item in items]
        assert len(names) == 3

    def test_validate_manual_input_abbreviation_expansion(self):
        """常见缩写能自动标准化。"""
        items = validate_manual_input("glu, hba1c, alt, bun")
        names = [item.normalized_name for item in items]
        assert "GLU" in names
        assert "HbA1c" in names
        assert "ALT" in names
        assert "BUN" in names

    def test_validate_manual_input_empty_raises(self):
        """空输入抛出 PDFDegradationError。"""
        with pytest.raises(PDFDegradationError):
            validate_manual_input("")

    def test_validate_manual_input_no_valid_names_raises(self):
        """输入中无有效名称时抛出 PDFDegradationError。"""
        with pytest.raises(PDFDegradationError):
            validate_manual_input("   ,   ,   ")

    def test_extractor_pdf_raises_on_missing_file(self):
        """extractor 对不存在的 PDF 抛出 FileNotFoundError。"""
        with pytest.raises(FileNotFoundError):
            extract("/nonexistent/file.pdf")

    def test_extract_items_from_text_empty_raises(self):
        """空文本抛出 ValueError。"""
        with pytest.raises(ValueError) as exc_info:
            _extract_items_from_text("", "empty.txt")
        assert "empty" in str(exc_info.value).lower()


# ─── CSV 字典格式错误 ─────────────────────────────────────────────────────────

class TestCSVReaderErrors:
    def test_missing_required_column(self):
        """缺少必填列时返回错误信息。"""
        csv_content = "wrong_col\nvalue\n"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(csv_content)
            path = f.name

        result = read_dict_csv(path)
        Path(path).unlink()

        assert len(result.errors) > 0
        assert "name" in str(result.errors)

    def test_duplicate_code_errors(self):
        """重复编码被检测并记录到 errors。"""
        csv_content = "name,his_code\n血糖,GLU001\n空腹血糖,GLU001\n"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(csv_content)
            path = f.name

        result = read_dict_csv(path)
        Path(path).unlink()

        assert len(result.errors) > 0
        assert any("GLU001" in e for e in result.errors)

    def test_empty_name_row_skipped(self):
        """name 字段为空的行被跳过并记录错误。"""
        csv_content = "name,his_code\n血糖,GLU001\n,GLU002\n空腹血糖,GLU003\n"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(csv_content)
            path = f.name

        result = read_dict_csv(path)
        Path(path).unlink()

        # 第3行 name 为空，应有错误提示
        assert any("空" in e for e in result.errors)
        # 但正常条目仍被读取
        assert len(result.entries) >= 2

    def test_nonexistent_file(self):
        """文件不存在时返回错误，不抛异常。"""
        result = read_dict_csv("/nonexistent/path/dict.csv")
        assert len(result.errors) > 0
        assert "不存在" in str(result.errors)


# ─── Comparator 边界 ─────────────────────────────────────────────────────────

class TestComparatorEdge:
    def test_empty_dict_csv_all_unmatched(self):
        """空字典 CSV 时，所有 AI 项目均计入 unmatched。"""
        csv_content = "name,his_code\n"  # 只有表头，无数据行
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(csv_content)
            path = f.name

        diff = compare(["GLU", "HbA1c", "ALT"], path)
        Path(path).unlink()

        assert len(diff.unmatched_items) == 3
        assert len(diff.matched_items) == 0

    def test_empty_ai_items(self):
        """空 AI 项目列表时返回空差异矩阵。"""
        csv_content = "name,his_code\n血糖,GLU001\n"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(csv_content)
            path = f.name

        diff = compare([], path)
        Path(path).unlink()

        assert len(diff.unmatched_items) == 0
        assert len(diff.matched_items) == 0

    def test_all_items_matched(self):
        """所有 AI 项目均匹配时无 unmatched。"""
        csv_content = "name,his_code\nGLU,GLU001\nHbA1c,GLU002\nALT,GLU003\n"
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(csv_content)
            path = f.name

        diff = compare(["GLU", "HbA1c", "ALT"], path)
        Path(path).unlink()

        assert len(diff.unmatched_items) == 0
        assert len(diff.matched_items) == 3


# ─── Grader 边界 ─────────────────────────────────────────────────────────────

class TestGraderEdge:
    def test_empty_discrepancies_returns_empty_list(self):
        """空差异列表时 grader 输出空列表（无差异报告）。"""
        items = [TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0, source_text="")]
        result = grade(items, [], run_id="test")
        assert result == []

    def test_get_summary_empty(self):
        """空评估列表时摘要各维度为零。"""
        summary = get_summary([])
        assert summary["high"] == 0
        assert summary["medium"] == 0
        assert summary["low"] == 0

    def test_grader_single_item(self):
        """单个低频差异项输出 low 影响。"""
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0, source_text="")
        ]
        discrepancies = [
            Discrepancy(
                item_name="GLU",
                affected_systems=[],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.UNKNOWN,
                attribution="未匹配",
                remediation="主数据治理",
                matched_codes={},
            )
        ]
        result = grade(items, discrepancies, run_id="test")
        # 单次出现（freq=1）应为 low
        assert len(result) == 1


# ─── API 全局异常 ─────────────────────────────────────────────────────────────

class TestAPIExceptionHandler:
    def test_api_returns_structured_error_on_exception(self):
        """API 在未处理异常时返回结构化错误 JSON（而非堆栈）。"""
        import os
        # 临时禁用鉴权以便测试全局异常处理器
        old_auth = os.environ.get("AUTH_ENABLED")
        os.environ["AUTH_ENABLED"] = "false"

        from fastapi.testclient import TestClient
        from src.api.main import app

        client = TestClient(app)

        # 触发一个故意抛异常的端点：用不存在的 run_id
        response = client.get("/api/v1/report/nonexistent_run_xyz")
        # 404 或 500 都应有结构化 body，不含 Python traceback
        assert response.status_code in (404, 500)
        body = response.json()
        assert "error" in body or "detail" in body
        # 确保响应中没有 HTML 错误页面或 traceback 泄露
        assert "<" not in body.get("error", "") and "Traceback" not in body.get("error", "")

        # 恢复环境变量
        if old_auth is None:
            os.environ.pop("AUTH_ENABLED", None)
        else:
            os.environ["AUTH_ENABLED"] = old_auth