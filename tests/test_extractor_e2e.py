"""semanticExtractor 端到端集成测试."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

# 项目根目录（tests/ → semantic-align-validator/）
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SRC_DIR = PROJECT_ROOT / "src"


class TestExtractorE2E:
    """semanticExtractor 模块端到端测试。"""

    def test_extractor_outputs_non_empty_list(self):
        """对 sample_ai_report.json 运行完整 extractor，验证输出 TestItem 列表非空。"""
        sys.path.insert(0, str(SRC_ROOT := PROJECT_ROOT / "src"))
        from src.extractor.extractor import extract

        ai_report_path = DATA_DIR / "sample_ai_report.json"
        items = extract(str(ai_report_path))

        assert isinstance(items, list), "extract 应返回 list"
        assert len(items) > 0, "extract 结果不应为空"
        # 验证每个 item 有必要字段
        for item in items:
            assert item.name, "TestItem.name 不应为空"
            assert item.ner_confidence is not None, "ner_confidence 应有值"

    def test_cli_validate_runs_end_to_end(self):
        """对 sample_ai_report.json + sample_dict.csv 运行 CLI validate，验证端到端流程。"""
        ai_report = str(DATA_DIR / "sample_ai_report.json")
        dict_csv = str(DATA_DIR / "sample_dict.csv")

        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            # 运行 CLI validate
            result = subprocess.run(
                [
                    sys.executable, "-m", "src.cli.cli",
                    "validate",
                    "--ai-report", ai_report,
                    "--dict", dict_csv,
                    "--output", str(output_dir),
                    "--format", "all",
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            )

            # CLI 应成功（退出码 0），或退出码 3（无差异但仍生成报告）
            assert result.returncode in (0, 3), (
                f"CLI validate 失败，退出码={result.returncode}\n"
                f"stdout: {result.stdout}\n"
                f"stderr: {result.stderr}"
            )
            assert "解析完成" in result.stdout, "解析阶段应成功"
            assert "比对完成" in result.stdout, "比对阶段应成功"
            assert "影响分级完成" in result.stdout, "分级阶段应成功"

    def test_json_report_generated_and_nonempty(self):
        """验证 JSON 报告生成且内容非空。"""
        ai_report = str(DATA_DIR / "sample_ai_report.json")
        dict_csv = str(DATA_DIR / "sample_dict.csv")

        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            result = subprocess.run(
                [
                    sys.executable, "-m", "src.cli.cli",
                    "validate",
                    "--ai-report", ai_report,
                    "--dict", dict_csv,
                    "--output", str(output_dir),
                    "--format", "json",
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            )

            json_report = output_dir / "discrepancy_report.json"
            assert json_report.exists(), f"JSON 报告未生成，stderr: {result.stderr}"

            content = json_report.read_text(encoding="utf-8")
            assert len(content) > 0, "JSON 报告内容不应为空"

            report_data = json.loads(content)
            assert "summary" in report_data, "报告应含 summary 字段"
            assert "discrepancies" in report_data, "报告应含 discrepancies 字段"
            # 验证摘要结构
            assert "total_discrepancies" in report_data["summary"]
            assert "high_impact" in report_data["summary"]

    def test_markdown_report_generated_and_nonempty(self):
        """验证 Markdown 报告生成且内容非空。"""
        ai_report = str(DATA_DIR / "sample_ai_report.json")
        dict_csv = str(DATA_DIR / "sample_dict.csv")

        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            result = subprocess.run(
                [
                    sys.executable, "-m", "src.cli.cli",
                    "validate",
                    "--ai-report", ai_report,
                    "--dict", dict_csv,
                    "--output", str(output_dir),
                    "--format", "md",
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            )

            md_report = output_dir / "discrepancy_report.md"
            assert md_report.exists(), f"Markdown 报告未生成，stderr: {result.stderr}"

            content = md_report.read_text(encoding="utf-8")
            assert len(content) > 0, "Markdown 报告内容不应为空"
            # Markdown 应含表格语法
            assert "|" in content, "Markdown 报告应含表格"

    def test_discrepancy_count_matches_expected(self):
        """验证差异项数量与样例数据预期一致（样例含 3+ 处差异）。"""
        ai_report = str(DATA_DIR / "sample_ai_report.json")
        dict_csv = str(DATA_DIR / "sample_dict.csv")

        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            subprocess.run(
                [
                    sys.executable, "-m", "src.cli.cli",
                    "validate",
                    "--ai-report", ai_report,
                    "--dict", dict_csv,
                    "--output", str(output_dir),
                    "--format", "json",
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            )

            json_report = output_dir / "discrepancy_report.json"
            report_data = json.loads(json_report.read_text(encoding="utf-8"))

            total = report_data["summary"]["total_discrepancies"]
            # 样例数据中引入的差异项：ESR、PCT、WBC、PT、APTT、TT、FIB、D-Dimer
            # 共 8 项在 sample_ai_report.json 中出现但不在 sample_dict.csv 中
            assert total >= 3, f"差异项数量应≥3（样例含 ESR/PCT/WBC/PT/APTT/TT/FIB/D-Dimer 等），实际: {total}"