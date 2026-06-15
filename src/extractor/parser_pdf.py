"""PDF parser for AI product output using pdfplumber."""
from pathlib import Path
from typing import Optional

from src.shared.types import TestItem


def extract_from_pdf(file_path: str | Path) -> list[TestItem]:
    """
    Extract lab test items from PDF AI report using pdfplumber.

    Graceful degradation: if PDF parsing fails, raises a friendly error
    rather than a raw pdfplumber exception.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    try:
        import pdfplumber
    except ImportError as exc:
        raise ImportError(
            "pdfplumber is required to parse PDF files. "
            "Install it with: pip install pdfplumber"
        ) from exc

    text_parts: list[str] = []
    try:
        with pdfplumber.open(path) as pdf:
            page_count = len(pdf.pages)
            if page_count == 0:
                raise ValueError(f"PDF '{path.name}' has no pages")
            for page in pdf.pages:
                page_text: Optional[str] = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except ValueError:
        # Re-raise ValueErrors unchanged so test matchers can detect them
        raise
    except Exception as exc:
        raise RuntimeError(
            f"Failed to extract text from PDF '{path.name}'. "
            "The file may be scanned (image-based) or corrupted. "
            "Consider converting it to text format (.txt or .json) first. "
            f"Original error: {exc}"
        ) from exc

    if not text_parts:
        raise ValueError(f"No text content could be extracted from PDF '{path.name}'")

    full_text = "\n".join(text_parts)
    return _extract_items_from_text(full_text, path.name)


def _extract_items_from_text(text: str, source_name: str) -> list[TestItem]:
    """Reusable extraction logic shared by PDF and TXT parsers."""
    import re

    LAB_TEST_PATTERNS = [
        r"\b(GLU|HbA1c|ALT|AST|Cr|BUN|TC|TG|HDL|LDL|ALP|GGT|CK|LDH|Amy|TBil|DBil|IBil|ALB|TP|ALB/GLB)\b",
        r"\u7a33\u80a0\u51c6\u3001\u7532\u80a0\u51c6",
        r"\u7a33\u80a0\u51c6\u3010\u5404\u79cd\u5173\u952e\u836f\u7269\u5411\u91cf\u3011",
        r"\u5c34\u7c89\u7c9f\u767d\u8d28\u3001\u88c5\u80fa\u9178\u8fc7\u6cbb\u5316\u9166",
        r"\u8840\u7d27\u3001\u8840\u7f50\u3001\u8840\u6db2\u8131\u6c34\u9178\u8fc7\u6cbb\u5316\u9166",
    ]
    TEST_ITEM_REGEX = re.compile("|".join(LAB_TEST_PATTERNS), re.IGNORECASE)

    if not text.strip():
        raise ValueError("Source text is empty")

    matches = TEST_ITEM_REGEX.findall(text)
    if not matches:
        raise ValueError(f"No lab test items found in text from '{source_name}'")

    seen = set()
    items = []
    for m in matches:
        if isinstance(m, tuple):
            name: str = next((g for g in m if g), m[0])
        else:
            name = m
        name = name.upper() if len(name) <= 6 and name.isalpha() else name
        if name in seen:
            continue
        seen.add(name)
        items.append(TestItem(name=name, normalized_name=name, ner_confidence=0.8, source_text=source_name))

    if not items:
        raise ValueError(f"No test items extracted after deduplication from '{source_name}'")
    return items