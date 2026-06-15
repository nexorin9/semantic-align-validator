"""Markdown 差异报告生成器"""
from pathlib import Path
from typing import List, Optional

from ..shared.types import Discrepancy, ImpactLevel, ValidationRun


def generate_markdown_report(
    run: ValidationRun,
    discrepancies: List[Discrepancy],
    output_path: Optional[Path] = None,
) -> str:
    """生成 Markdown 格式差异报告"""
    lines = []

    # 标题
    lines.append("# 医技AI临床语义对齐验证报告")
    lines.append("")
    lines.append(f"**验证ID**: `{run.run_id}`  ")
    lines.append(f"**执行时间**: {run.timestamp}  ")
    lines.append(f"**AI产品**: {run.ai_product_name} (版本: {run.ai_version})  ")
    lines.append(f"**字典版本**: {run.dict_version}  ")
    lines.append("")

    # 执行摘要
    lines.append("## 执行摘要")
    lines.append("")

    if not discrepancies:
        lines.append("✅ **本次验证未发现语义不一致项**")
        lines.append("")
    else:
        high = sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.HIGH)
        medium = sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.MEDIUM)
        low = sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.LOW)

        lines.append(f"共发现 **{len(discrepancies)}** 项语义不一致：")
        lines.append(f"- 🔴 高影响: {high} 项")
        lines.append(f"- 🟡 中影响: {medium} 项")
        lines.append(f"- 🟢 低影响: {low} 项")
        lines.append("")

    # 差异明细表
    if discrepancies:
        lines.append("## 差异明细")
        lines.append("")
        lines.append(
            "| 检验项目 | 受影响系统 | 差异类型 | 临床影响 | 归因 | 修复建议 |"
        )
        lines.append(
            "|----------|------------|----------|----------|------|----------|"
        )

        for d in discrepancies:
            impact_emoji = {
                ImpactLevel.HIGH: "🔴 高",
                ImpactLevel.MEDIUM: "🟡 中",
                ImpactLevel.LOW: "🟢 低",
            }.get(d.clinical_impact, "未知")

            lines.append(
                f"| {d.item_name} | {d.affected_systems} | "
                f"{d.discrepancy_type} | {impact_emoji} | "
                f"{d.attribution} | {d.remediation} |"
            )

        lines.append("")

    # 修复优先级清单
    if discrepancies:
        lines.append("## 修复优先级清单")
        lines.append("")
        lines.append("| 优先级 | 检验项目 | 临床影响 | 修复建议 |")
        lines.append("|--------|----------|----------|----------|")

        # 按影响级别排序
        sorted_disc = sorted(
            discrepancies,
            key=lambda d: (
                0 if d.clinical_impact == ImpactLevel.HIGH else
                1 if d.clinical_impact == ImpactLevel.MEDIUM else 2
            ),
        )

        for i, d in enumerate(sorted_disc, 1):
            priority_label = (
                "P1 🔴" if d.clinical_impact == ImpactLevel.HIGH else
                "P2 🟡" if d.clinical_impact == ImpactLevel.MEDIUM else
                "P3 🟢"
            )
            lines.append(
                f"| {priority_label} | {d.item_name} | "
                f"{d.clinical_impact.value} | {d.remediation} |"
            )

        lines.append("")
        lines.append("**修复说明**：")
        lines.append("- P1 (🔴 高影响)：建议优先治理主数据，补充编码映射")
        lines.append("- P2 (🟡 中影响)：可与AI厂商协商修正AI侧假设")
        lines.append("- P3 (🟢 低影响)：记录在案，后续版本迭代时处理")

    # 页脚
    lines.append("---")
    lines.append("")
    lines.append("*本报告由 语义对齐验证框架 自动生成 | 验证ID: `{run.run_id}`*")

    report = "\n".join(lines)

    if output_path:
        output_path.write_text(report, encoding="utf-8")

    return report
