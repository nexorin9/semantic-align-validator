"""tests/test_md_report.py - Markdown报告生成器测试"""
import pytest
from datetime import datetime
from pathlib import Path
import tempfile

from src.reporter.md_report import generate_markdown_report
from src.shared.types import (
    Discrepancy,
    DiscrepancyType,
    ImpactLevel,
    SystemType,
    TestItem,
    ValidationRun,
)


def _make_run() -> ValidationRun:
    return ValidationRun(
        run_id="run-test-001",
        timestamp=datetime(2026, 6, 15, 10, 0, 0),
        ai_product_name="TestAI",
        ai_version="1.0",
        dict_version="v20250601",
        status="completed",
    )


def _make_discrepancies() -> list[Discrepancy]:
    return [
        Discrepancy(
            item_name="空腹血糖",
            affected_systems=[SystemType.HIS, SystemType.LIS],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.HIGH,
            attribution="字典版本差异",
            remediation="主数据治理",
        ),
        Discrepancy(
            item_name="ALT",
            affected_systems=[SystemType.EMR],
            discrepancy_type=DiscrepancyType.ALIAS_CONFLICT,
            clinical_impact=ImpactLevel.MEDIUM,
            attribution="EMR字典缺少别名",
            remediation="AI侧适配",
        ),
        Discrepancy(
            item_name="HbA1c",
            affected_systems=[SystemType.INSURANCE],
            discrepancy_type=DiscrepancyType.UNIT_MISMATCH,
            clinical_impact=ImpactLevel.LOW,
            attribution="单位换算未统一",
            remediation="记录在案",
        ),
    ]


def test_markdown_report_with_discrepancies():
    """验证含差异项的报告生成"""
    run = _make_run()
    discs = _make_discrepancies()

    report = generate_markdown_report(run, discs)

    assert "医技AI临床语义对齐验证报告" in report
    assert "run-test-001" in report
    assert "TestAI" in report
    assert "空腹血糖" in report
    assert "ALT" in report
    assert "HbA1c" in report
    # 摘要统计
    assert "3" in report
    assert "🔴 高影响: 1" in report
    assert "🟡 中影响: 1" in report
    assert "🟢 低影响: 1" in report
    # 表格头
    assert "| 检验项目 |" in report
    assert "| 受影响系统 |" in report
    # 优先级清单
    assert "## 修复优先级清单" in report
    assert "P1 🔴" in report


def test_markdown_report_empty_discrepancies():
    """验证无差异项的报告"""
    run = _make_run()

    report = generate_markdown_report(run, [])

    assert "✅ **本次验证未发现语义不一致项**" in report
    assert "差异明细" not in report


def test_markdown_report_file_output():
    """验证文件输出"""
    run = _make_run()
    discs = _make_discrepancies()

    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = Path(tmpdir) / "report.md"
        report = generate_markdown_report(run, discs, output_path=output_path)

        assert output_path.exists()
        content = output_path.read_text(encoding="utf-8")
        assert content == report
        assert "空腹血糖" in content


def test_markdown_table_format():
    """验证表格格式（可粘贴进文档）"""
    run = _make_run()
    discs = _make_discrepancies()

    report = generate_markdown_report(run, discs)

    lines = report.split("\n")
    table_lines = [l for l in lines if l.startswith("|")]
    # 至少有表头、分隔线、数据行
    assert len(table_lines) >= 5

    # 找到差异明细表和优先级表，分别校验内部一致性
    # 差异明细表：| 检验项目 | 受影响系统 | ...
    # 优先级表：| 优先级 | 检验项目 | 临床影响 | 修复建议 |
    table_sections = []
    current = []
    for line in lines:
        if line.startswith("|") and ("检验项目" in line or "优先级" in line):
            if current:
                table_sections.append(current)
            current = [line]
        elif line.startswith("|"):
            current.append(line)
    if current:
        table_sections.append(current)

    for section in table_sections:
        first_count = section[0].count("|")
        for line in section:
            assert line.count("|") == first_count, f"字段数不一致: {line}"
