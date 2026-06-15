"""TXT parser for AI product output."""
import re
from pathlib import Path

from src.shared.types import TestItem

# Common lab test name patterns
LAB_TEST_PATTERNS = [
    r"\b(GLU|HbA1c|ALT|AST|Cr|BUN|TC|TG|HDL|LDL|ALP|GGT|CK|LDH|Amy|TBil|DBil|IBil|ALB|TP|ALB/GLB)\b",
    r"\b(\u7a33\u80a0\u51c6\u3001\u7532\u80a0\u51c6)\b",  # \u7a33\u80a0\u51c6 = \u7a33\u80a0\u51c6
    r"\b(\u7a33\u80a0\u51c6\u3010\u5404\u79cd\u5173\u952e\u836f\u7269\u5411\u91cf\u3011)\b",
    r"\u5c34\u7c89\u7c9f\u767d\u8d28\u3001\u88c5\u80fa\u9178\u8fc7\u6c27\u5316\u9166",
    r"\u8840\u7d27\u3001\u8840\u7f50\u3001\u8840\u6db2\u8131\u6c34\u9178\u8fc7\u6c27\u5316\u9166",
]

TEST_ITEM_REGEX = re.compile(
    "|".join(LAB_TEST_PATTERNS),
    re.IGNORECASE,
)


def extract_from_txt(file_path: str | Path) -> list[TestItem]:
    """Extract lab test items from free-text AI report."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    with open(path, encoding="utf-8") as f:
        text = f.read()

    if not text.strip():
        raise ValueError("TXT file is empty")

    matches = TEST_ITEM_REGEX.findall(text)
    if not matches:
        raise ValueError("No lab test items found in TXT")

    seen = set()
    items = []
    for m in matches:
        # m may be a tuple if regex groups matched; flatten to first non-empty
        if isinstance(m, tuple):
            name = next((g for g in m if g), m[0])
        else:
            name = m
        name = name.upper() if len(name) <= 6 and name.isalpha() else name
        if name in seen:
            continue
        seen.add(name)
        items.append(TestItem(name=name, normalized_name=name, ner_confidence=0.8, source_text="txt"))

    if not items:
        raise ValueError("No test items extracted after deduplication")
    return items
