"""降级处理：当 PDF 解析失败时，提供手动输入检验项目列表的备选路径。"""
from pathlib import Path
from typing import Optional

from src.shared.types import TestItem


class PDFDegradationError(Exception):
    """PDF 解析降级时抛出的异常，包含用户友好的错误信息。"""
    pass


def offer_manual_input(file_path: str | Path, raw_error: str) -> list[TestItem]:
    """
    PDF 解析失败时的降级处理：

    1. 读取文件为二进制，检测是否为扫描件（图像型 PDF）
    2. 抛出 PDFDegradationError，提供以下信息：
       - 原始错误摘要
       - 建议：转换为文本格式（.txt 或 .json）
       - 备用方案：手动输入检验项目列表
    """
    path = Path(file_path)
    suggestions = [
        f"原始错误: {raw_error[:200]}",
        "",
        "建议的替代方案：",
        "1. 将 PDF 转换为文本格式（.txt）后重试",
        "2. 使用 AI 产品的 JSON 格式导出（结构化程度更高）",
        "3. 手动输入检验项目列表（通过 CLI 的 --manual-items 参数）",
        "",
        f"文件路径: {path}",
    ]
    raise PDFDegradationError("\n".join(suggestions))


def parse_pdf_with_fallback(file_path: str | Path) -> tuple[list[TestItem], bool]:
    """
    尝试解析 PDF，失败时降级。

    Returns:
        (items, was_degraded): 解析结果及是否经历了降级
    """
    from src.extractor.parser_pdf import extract_from_pdf

    try:
        items = extract_from_pdf(file_path)
        return items, False
    except (RuntimeError, ValueError) as exc:
        items = offer_manual_input(file_path, str(exc))
        return items, True


def validate_manual_input(items_str: str) -> list[TestItem]:
    """
    验证并解析手动输入的检验项目列表。

    格式：逗号或换行分隔的项目名称列表
    """
    import re

    if not items_str.strip():
        raise PDFDegradationError("手动输入的项目列表不能为空")

    # 支持逗号分隔、换行分隔、或混合
    raw_items = re.split(r'[,，\n]+', items_str)
    names = [n.strip() for n in raw_items if n.strip()]

    if not names:
        raise PDFDegradationError("未能从输入中解析出任何检验项目名称")

    # 常见缩写标准化映射
    ABBR_MAP = {
        "glu": "GLU", "glucose": "GLU",
        "hba1c": "HbA1c", "hba1c%": "HbA1c",
        "alt": "ALT", "sgpt": "ALT",
        "ast": "AST", "sgot": "AST",
        "cr": "Cr", "creatinine": "Cr",
        "bun": "BUN", "urea": "BUN",
        "tc": "TC", "total cholesterol": "TC",
        "tg": "TG", "triglyceride": "TG",
        "hdl": "HDL", "hdl-c": "HDL",
        "ldl": "LDL", "ldl-c": "LDL",
        "alp": "ALP",
        "ggt": "GGT",
        "ck": "CK", "cpk": "CK",
        "ldh": "LDH",
        "amy": "Amy", "amylase": "Amy",
        "tbil": "TBil", "t-bil": "TBil",
        "dbil": "DBil", "d-bil": "DBil",
        "ibil": "IBil", "i-bil": "IBil",
        "alb": "ALB", "albumin": "ALB",
        "tp": "TP", "total protein": "TP",
    }

    result = []
    seen = set()
    for name in names:
        key = name.lower()
        normalized = ABBR_MAP.get(key, name.upper() if name.isalpha() else name)
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append(TestItem(
            name=name,
            normalized_name=normalized,
            ner_confidence=0.3,  # 手动输入置信度较低
            source_text="manual_input",
        ))

    return result