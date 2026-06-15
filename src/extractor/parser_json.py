"""JSON parser for AI product output."""
import json
from pathlib import Path
from typing import Any

from src.shared.types import TestItem


def parse_ai_report_json(file_path: str | Path) -> list[str] | list[dict[str, Any]]:
    """
    Parse AI product JSON format output.
    Extracts 'conclusions' and 'test_items_referenced' fields.
    Supports two structures:
      1. Top-level: { "test_items_referenced": ["GLU", "HbA1c", ...] }
      2. Nested:   { "conclusions": [{ "test_items_referenced": ["GLU", ...], ... }, ...] }
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object")

    # Top-level flat list (e.g. { "test_items_referenced": ["GLU", ...] })
    top_level = data.get("test_items_referenced", [])
    if isinstance(top_level, list) and top_level:
        if not isinstance(top_level[0], dict):
            # Already a flat list of strings or {name:} objects
            return top_level
        # top_level is a list of dicts with no direct name field — treat as conclusions below

    # Nested structure: { "conclusions": [{ "test_items_referenced": [...], ... }, ...] }
    conclusions = data.get("conclusions", [])
    if isinstance(conclusions, list) and conclusions:
        all_items: list[str] = []
        for conclusion in conclusions:
            if not isinstance(conclusion, dict):
                continue
            refs = conclusion.get("test_items_referenced", [])
            if isinstance(refs, list):
                for r in refs:
                    if isinstance(r, str):
                        all_items.append(r)
                    elif isinstance(r, dict):
                        name = r.get("name")
                        if name:
                            all_items.append(name)
        if all_items:
            return all_items

    # Fallback: top-level list of strings / {name:} objects
    if isinstance(top_level, list) and top_level:
        return top_level

    raise ValueError("No test items found in JSON")


def extract_test_items(file_path: str | Path) -> list[TestItem]:
    """Extract TestItem list from AI JSON report."""
    raw_items = parse_ai_report_json(file_path)
    items = []
    for idx, raw in enumerate(raw_items):
        if isinstance(raw, str):
            items.append(
                TestItem(name=raw, normalized_name=raw, ner_confidence=1.0, source_text="json")
            )
        elif isinstance(raw, dict):
            name = raw.get("name", "")
            confidence = raw.get("ner_confidence", 1.0)
            items.append(
                TestItem(name=name, normalized_name=name, ner_confidence=confidence, source_text="json")
            )
        else:
            raise ValueError(f"Unexpected item type at index {idx}: {type(raw)}")
    return items
