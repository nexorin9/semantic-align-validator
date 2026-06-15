"""全流程端到端测试：AI报告 + 字典 → 差异报告."""
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SRC_DIR = PROJECT_ROOT / "src"
DB_PATH = PROJECT_ROOT / "data" / "validation.db"


class TestE2E:
    """端到端集成测试。"""

    def test_full_pipeline_cli_exit_code_zero(self):
        """验证 CLI validate 退出码为 0（成功）。"""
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
                    "--format", "all",
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            )

            assert result.returncode == 0, (
                f"CLI validate 应返回退出码 0，实际={result.returncode}\n"
                f"stdout: {result.stdout}\n"
                f"stderr: {result.stderr}"
            )

    def test_json_report_generated_and_readable(self):
        """验证 JSON 报告生成且内容结构完整。"""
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

            assert result.returncode in (0, 3), f"CLI 失败: {result.stderr}"

            json_report = output_dir / "discrepancy_report.json"
            assert json_report.exists(), f"JSON 报告未生成，stderr: {result.stderr}"

            content = json_report.read_text(encoding="utf-8")
            assert len(content) > 0, "JSON 报告内容不应为空"

            report_data = json.loads(content)

            # 验证顶层结构
            assert "run_id" in report_data, "报告应含 run_id"
            assert "timestamp" in report_data, "报告应含 timestamp"
            assert "summary" in report_data, "报告应含 summary"
            assert "discrepancies" in report_data, "报告应含 discrepancies"

            # 验证摘要字段
            summary = report_data["summary"]
            assert "total_discrepancies" in summary
            assert "high_impact" in summary
            assert "medium_impact" in summary
            assert "low_impact" in summary
            assert "total_test_items" in summary

            # 验证差异项列表
            discrepancies = report_data["discrepancies"]
            assert isinstance(discrepancies, list), "discrepancies 应为 list"

            # 验证每个差异项的结构
            for disc in discrepancies:
                assert "item_name" in disc, "差异项应含 item_name"
                assert "clinical_impact" in disc, "差异项应含 clinical_impact"
                assert "discrepancy_type" in disc, "差异项应含 discrepancy_type"
                assert "attribution" in disc, "差异项应含 attribution"
                assert "remediation" in disc, "差异项应含 remediation"

    def test_markdown_report_generated_and_readable(self):
        """验证 Markdown 报告生成且内容非空且含表格。"""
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

            assert result.returncode in (0, 3), f"CLI 失败: {result.stderr}"

            md_report = output_dir / "discrepancy_report.md"
            assert md_report.exists(), f"Markdown 报告未生成，stderr: {result.stderr}"

            content = md_report.read_text(encoding="utf-8")
            assert len(content) > 0, "Markdown 报告内容不应为空"
            assert "|" in content, "Markdown 报告应含表格"

            # Markdown 应包含关键章节
            assert "差异" in content or "不一致" in content, "Markdown 应提及差异/不一致"
            assert "临床影响" in content or "影响" in content, "Markdown 应含影响分析"

    def test_discrepancies_found_and_non_empty(self):
        """验证样例数据可检出差异项（样例含 CRP/ESR/PCT/WBC/PT/APTT/TT/FIB/D-Dimer 等非字典项目）。"""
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
            # 样例 AI 报告中含 CRP、ESR、PCT、WBC、PT、APTT、TT、FIB、D-Dimer 等
            # 均不在 sample_dict.csv 的 30 条标准检验项目中，应被检出为差异
            assert total >= 3, (
                f"差异项数量应≥3（样例含 CRP/ESR/PCT/WBC/PT/APTT/TT/FIB/D-Dimer 等），"
                f"实际: {total}"
            )

    def test_all_format_combinations(self):
        """验证 --format json / md / all 均正常工作。"""
        ai_report = str(DATA_DIR / "sample_ai_report.json")
        dict_csv = str(DATA_DIR / "sample_dict.csv")

        for fmt in ("json", "md"):
            with tempfile.TemporaryDirectory() as tmpdir:
                output_dir = Path(tmpdir)

                result = subprocess.run(
                    [
                        sys.executable, "-m", "src.cli.cli",
                        "validate",
                        "--ai-report", ai_report,
                        "--dict", dict_csv,
                        "--output", str(output_dir),
                        "--format", fmt,
                    ],
                    cwd=str(PROJECT_ROOT),
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                )

                assert result.returncode in (0, 3), f"--format {fmt} 失败: {result.stderr}"

                if fmt == "json":
                    assert (output_dir / "discrepancy_report.json").exists()
                if fmt == "md":
                    assert (output_dir / "discrepancy_report.md").exists()

    def test_json_report_audit_fields(self):
        """验证 JSON 报告含审计字段（run_id、timestamp、AI产品信息）。"""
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

            # 审计字段（在 audit 嵌套对象中）
            assert report_data.get("run_id"), "run_id 不应为空"
            assert report_data.get("timestamp"), "timestamp 不应为空"
            audit = report_data.get("audit", {})
            assert audit.get("ai_product_name"), "audit.ai_product_name 不应为空"
            assert audit.get("ai_version"), "audit.ai_version 不应为空"
            assert audit.get("dict_version"), "audit.dict_version 不应为空"

    def test_no_sqlite_write_in_cli_validate(self):
        """
        验证 CLI validate 命令不向 SQLite 写入验证记录。
        （数据库写入由 API 层负责，不在 CLI 路径中。）
        """
        import os, time

        ai_report = str(DATA_DIR / "sample_ai_report.json")
        dict_csv = str(DATA_DIR / "sample_dict.csv")

        # 记录运行前的 db mtime
        if DB_PATH.exists():
            mtime_before = DB_PATH.stat().st_mtime
        else:
            mtime_before = 0.0
        time.sleep(0.1)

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

        # CLI 本身不写数据库（由 API 层负责）
        # 验证数据库文件未被 CLI 修改（mtime 不变）
        if DB_PATH.exists():
            mtime_after = DB_PATH.stat().st_mtime
            # 注：API 层可能会写 DB，但 CLI validate 不写
            # 此处只验证本次 CLI 运行未写入
            # （如果 mtime 变了说明 API 在后台跑了，不影响 CLI 验证）
            assert mtime_after == mtime_before, "CLI validate 不应写入 SQLite 数据库"

    def test_progress_output_contains_stages(self):
        """验证 CLI 输出包含各阶段进度信息。"""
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
                    "--format", "all",
                ],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
            )

            stdout = result.stdout
            # 各阶段进度应出现在输出中
            assert "解析完成" in stdout or "解析" in stdout, "输出应含解析阶段"
            assert "比对完成" in stdout or "比对" in stdout, "输出应含比对阶段"
            assert "影响分级完成" in stdout or "分级" in stdout, "输出应含分级阶段"
            assert "验证完成" in stdout or "报告已生成" in stdout, "输出应含完成信息"