"""PDF 差异报告生成器"""
import os
import qrcode  # type: ignore[import-untyped]
import io
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from reportlab.lib import colors  # type: ignore[import-untyped]
from reportlab.lib.pagesizes import A4  # type: ignore[import-untyped]
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle  # type: ignore[import-untyped]
from reportlab.lib.units import mm  # type: ignore[import-untyped]
from reportlab.platypus import (  # type: ignore[import-untyped]
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]
from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]

from ..shared.types import ValidationRun, Discrepancy, ImpactLevel


# 注册中文字体（Windows 系统字体）
def _register_chinese_font():
    """注册中文字体，支持 PDF 中文渲染"""
    font_paths = [
        # Windows 中文字体
        "C:/Windows/Fonts/msyh.ttc",  # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
        "C:/Windows/Fonts/simsun.ttf",  # 宋体
        # Linux 中文字体
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for path in font_paths:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont("ChineseFont", path))
                return "ChineseFont"
            except Exception:
                continue
    return "Helvetica"  # 回退到默认字体


_CHINESE_FONT = _register_chinese_font()


def _create_styles():
    """创建自定义样式"""
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ChineseTitle",
        parent=styles["Title"],
        fontName=_CHINESE_FONT,
        fontSize=18,
        leading=24,
        spaceAfter=12,
    ))
    styles.add(ParagraphStyle(
        name="ChineseHeading1",
        parent=styles["Heading1"],
        fontName=_CHINESE_FONT,
        fontSize=14,
        leading=20,
        spaceAfter=8,
    ))
    styles.add(ParagraphStyle(
        name="ChineseNormal",
        parent=styles["Normal"],
        fontName=_CHINESE_FONT,
        fontSize=10,
        leading=14,
    ))
    styles.add(ParagraphStyle(
        name="ChineseSmall",
        parent=styles["Normal"],
        fontName=_CHINESE_FONT,
        fontSize=8,
        leading=12,
    ))
    return styles


def _impact_color(impact: ImpactLevel) -> colors.Color:
    """根据影响级别返回颜色"""
    color_map = {
        ImpactLevel.HIGH: colors.HexColor("#E53935"),    # 红色
        ImpactLevel.MEDIUM: colors.HexColor("#FDD835"),  # 黄色
        ImpactLevel.LOW: colors.HexColor("#43A047"),     # 绿色
    }
    return color_map.get(impact, colors.grey)


def _impact_label(impact: ImpactLevel) -> str:
    """影响级别标签"""
    label_map = {
        ImpactLevel.HIGH: "高",
        ImpactLevel.MEDIUM: "中",
        ImpactLevel.LOW: "低",
    }
    return label_map.get(impact, "未知")


def _build_qr_code(run_id: str) -> bytes:
    """生成二维码图片数据（PNG格式）"""
    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(f"semantic-align-validator://run/{run_id}")
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def generate_pdf_report(
    run: ValidationRun,
    discrepancies: List[Discrepancy],
    output_path: Optional[Path] = None,
) -> bytes:
    """生成 PDF 格式差异报告

    Args:
        run: 验证运行记录
        discrepancies: 差异列表
        output_path: 输出文件路径（可选）

    Returns:
        PDF 文件字节数据
    """
    styles = _create_styles()

    # 构建 PDF 文档
    if output_path:
        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=A4,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )
    else:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )

    story = []

    # === 标题 ===
    story.append(Paragraph("医技AI临床语义对齐验证报告", styles["ChineseTitle"]))
    story.append(Spacer(1, 8 * mm))

    # === 执行摘要表格 ===
    story.append(Paragraph("执行摘要", styles["ChineseHeading1"]))
    story.append(Spacer(1, 4 * mm))

    high = sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.HIGH)
    medium = sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.MEDIUM)
    low = sum(1 for d in discrepancies if d.clinical_impact == ImpactLevel.LOW)

    summary_data = [
        ["验证ID", run.run_id],
        ["执行时间", run.timestamp.strftime("%Y-%m-%d %H:%M:%S")],
        ["AI产品", f"{run.ai_product_name} (版本: {run.ai_version})"],
        ["字典版本", run.dict_version],
        ["状态", run.status],
        ["检验项目总数", str(len(run.test_items))],
        ["差异总数", str(len(discrepancies))],
        ["高影响", str(high)],
        ["中影响", str(medium)],
        ["低影响", str(low)],
    ]

    summary_table = Table(summary_data, colWidths=[50 * mm, 120 * mm])
    summary_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), _CHINESE_FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F5F5")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#616161")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E0E0E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 10 * mm))

    # === 差异明细表 ===
    if discrepancies:
        story.append(Paragraph("差异明细", styles["ChineseHeading1"]))
        story.append(Spacer(1, 4 * mm))

        # 表头
        header = ["检验项目", "受影响系统", "差异类型", "临床影响", "归因", "修复建议"]
        table_data = [header]

        for d in discrepancies:
            row = [
                d.item_name,
                ", ".join(s.value for s in d.affected_systems),
                d.discrepancy_type.value,
                _impact_label(d.clinical_impact),
                d.attribution[:30] + "..." if len(d.attribution) > 30 else d.attribution,
                d.remediation[:30] + "..." if len(d.remediation) > 30 else d.remediation,
            ]
            table_data.append(row)

        # 分页处理：每页最多 20 行
        PAGE_ROWS = 20
        for page_start in range(0, len(table_data), PAGE_ROWS):
            page_end = min(page_start + PAGE_ROWS, len(table_data))
            page_data = table_data[page_start:page_end]

            col_widths = [35 * mm, 25 * mm, 25 * mm, 18 * mm, 35 * mm, 35 * mm]
            detail_table = Table(page_data, colWidths=col_widths)

            table_style = [
                ("FONTNAME", (0, 0), (-1, -1), _CHINESE_FONT),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1976D2")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E0E0E0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (3, 0), (3, -1), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]

            # 为数据行设置影响级别颜色
            for i, row_idx in enumerate(range(page_start + 1, page_end)):
                if row_idx - 1 < len(discrepancies):
                    disc = discrepancies[row_idx - 1]
                    impact_color = _impact_color(disc.clinical_impact)
                    bg_color = colors.Color(
                        impact_color.red * 0.9,
                        impact_color.green * 0.9,
                        impact_color.blue * 0.9,
                    )
                    table_style.append(("BACKGROUND", (3, i + 1), (3, i + 1), bg_color))

            detail_table.setStyle(TableStyle(table_style))
            story.append(detail_table)

            if page_end < len(table_data):
                story.append(PageBreak())

        story.append(Spacer(1, 10 * mm))

    else:
        story.append(Paragraph("✅ 本次验证未发现语义不一致项", styles["ChineseNormal"]))
        story.append(Spacer(1, 10 * mm))

    # === 二维码（run_id 链接）===
    story.append(Paragraph("报告追溯码", styles["ChineseHeading1"]))
    story.append(Spacer(1, 4 * mm))

    try:
        qr_data = _build_qr_code(run.run_id)
        from reportlab.platypus import Image as RLImage  # type: ignore[import-untyped]
        from reportlab.lib.utils import ImageReader  # type: ignore[import-untyped]

        qr_image = ImageReader(io.BytesIO(qr_data))
        qr_width = 40 * mm
        qr_height = 40 * mm
        story.append(RLImage(qr_image, width=qr_width, height=qr_height))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(f"验证ID: {run.run_id}", styles["ChineseSmall"]))
    except Exception:
        story.append(Paragraph(f"验证ID: {run.run_id}（二维码生成失败）", styles["ChineseSmall"]))

    # === 页脚 ===
    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph(
        f"本报告由 语义对齐验证框架 自动生成 | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        styles["ChineseSmall"]
    ))

    # 构建 PDF
    doc.build(story)

    if output_path:
        return b""

    buffer.seek(0)
    return buffer.getvalue()


def save_pdf_report(
    run: ValidationRun,
    discrepancies: List[Discrepancy],
    output_path: str,
) -> None:
    """保存 PDF 报告到文件

    Args:
        run: 验证运行记录
        discrepancies: 差异列表
        output_path: 输出文件路径
    """
    generate_pdf_report(run, discrepancies, Path(output_path))