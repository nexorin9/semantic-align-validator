"""NER engine for lab test entity extraction and disambiguation."""
import re
import os

from src.shared.types import TestItem

# ----------------------------------------------------------------------
# Lab test abbreviation -> canonical name mapping
# ----------------------------------------------------------------------
LAB_ALIAS_MAP: dict[str, str] = {
    # Blood glucose
    "GLU": "GLU",
    "GLU-Fasting": "GLU",
    "GLU Fasting": "GLU",
    "FPG": "GLU",
    "FBG": "GLU",
    "空腹血糖": "GLU",
    "血糖": "GLU",
    # Glycated hemoglobin
    "HbA1c": "HbA1c",
    "GHB": "HbA1c",
    "糖化血红蛋白": "HbA1c",
    # Liver enzymes
    "ALT": "ALT",
    "GPT": "ALT",
    "谷丙转氨酶": "ALT",
    "丙氨酸氨基转移酶": "ALT",
    "AST": "AST",
    "GOT": "AST",
    "谷草转氨酶": "AST",
    "天门冬氨酸氨基转移酶": "AST",
    # Kidney function
    "Cr": "Cr",
    "CRE": "Cr",
    "肌酐": "Cr",
    "BUN": "BUN",
    "UREA": "BUN",
    "尿素氮": "BUN",
    "尿素": "BUN",
    # Lipid panel
    "TC": "TC",
    "CHOL": "TC",
    "总胆固醇": "TC",
    "TG": "TG",
    "甘油三酯": "TG",
    "HDL": "HDL",
    "高密度脂蛋白": "HDL",
    "HDL-C": "HDL",
    "LDL": "LDL",
    "低密度脂蛋白": "LDL",
    "LDL-C": "LDL",
    # Other enzymes
    "ALP": "ALP",
    "碱性磷酸酶": "ALP",
    "GGT": "GGT",
    "GGTP": "GGT",
    "谷氨酰转肽酶": "GGT",
    "CK": "CK",
    "CPK": "CK",
    "肌酸激酶": "CK",
    "LDH": "LDH",
    "乳酸脱氢酶": "LDH",
    "Amy": "Amy",
    "AMY": "Amy",
    "淀粉酶": "Amy",
    # Bilirubin
    "TBil": "TBil",
    "T-Bil": "TBil",
    "总胆红素": "TBil",
    "DBil": "DBil",
    "D-Bil": "DBil",
    "直接胆红素": "DBil",
    "IBil": "IBil",
    "I-Bil": "IBil",
    "间接胆红素": "IBil",
    # Protein
    "ALB": "ALB",
    "白蛋白": "ALB",
    "TP": "TP",
    "总蛋白": "TP",
    "A/G": "ALB/GLB",
    "ALB/GLB": "ALB/GLB",
}

# ----------------------------------------------------------------------
# Regex patterns for text extraction (order-sensitive: longer match first)
# ----------------------------------------------------------------------
# Chinese patterns (full name first)
_CHINESE_PATTERNS: list[tuple[str, str]] = [
    # fmt: off
    (r"糖化血红蛋白", "HbA1c"),
    (r"谷丙转氨酶|丙氨酸氨基转移酶", "ALT"),
    (r"谷草转氨酶|天门冬氨酸氨基转移酶", "AST"),
    (r"碱性磷酸酶", "ALP"),
    (r"谷氨酰转肽酶", "GGT"),
    (r"肌酸激酶", "CK"),
    (r"乳酸脱氢酶", "LDH"),
    (r"淀粉酶", "Amy"),
    (r"总胆红素", "TBil"),
    (r"直接胆红素", "DBil"),
    (r"间接胆红素", "IBil"),
    (r"高密度脂蛋白", "HDL"),
    (r"低密度脂蛋白", "LDL"),
    (r"甘油三酯", "TG"),
    (r"总胆固醇", "TC"),
    (r"空腹血糖|血糖", "GLU"),
    (r"肌酐", "Cr"),
    (r"尿素氮|尿素", "BUN"),
    (r"白蛋白", "ALB"),
    (r"总蛋白", "TP"),
    # fmt: on
]

# English abbreviation patterns
# Use lookahead (?![a-zA-Z]) after each pattern to prevent substring false positives
# (e.g. "AST" in "Fasting") while still matching before Chinese characters
_EN_ABBREV_PATTERNS: list[tuple[str, str]] = [
    # fmt: off
    (r"HbA1c(?![a-zA-Z])|GHB(?![a-zA-Z])", "HbA1c"),
    (r"ALT(?![a-zA-Z])|GPT(?![a-zA-Z])", "ALT"),
    (r"AST(?![a-zA-Z])|GOT(?![a-zA-Z])", "AST"),
    (r"ALP(?![a-zA-Z])", "ALP"),
    (r"GGT(?![a-zA-Z])|GGTP(?![a-zA-Z])", "GGT"),
    (r"CK(?![a-zA-Z])|CPK(?![a-zA-Z])", "CK"),
    (r"LDH(?![a-zA-Z])", "LDH"),
    (r"Amy(?![a-zA-Z])|AMY(?![a-zA-Z])", "Amy"),
    (r"TBil(?![a-zA-Z])|T-Bil(?![a-zA-Z])", "TBil"),
    (r"DBil(?![a-zA-Z])|D-Bil(?![a-zA-Z])", "DBil"),
    (r"IBil(?![a-zA-Z])|I-Bil(?![a-zA-Z])", "IBil"),
    (r"HDL(?![a-zA-Z])|HDL-C(?![a-zA-Z])", "HDL"),
    (r"LDL(?![a-zA-Z])|LDL-C(?![a-zA-Z])", "LDL"),
    (r"TG(?![a-zA-Z])", "TG"),
    (r"TC(?![a-zA-Z])|CHOL(?![a-zA-Z])", "TC"),
    (r"GLU(?![a-zA-Z])|FPG(?![a-zA-Z])|FBG(?![a-zA-Z])", "GLU"),
    (r"Cr(?![a-zA-Z])|CRE(?![a-zA-Z])", "Cr"),
    (r"BUN(?![a-zA-Z])|UREA(?![a-zA-Z])", "BUN"),
    (r"ALB(?![a-zA-Z])", "ALB"),
    (r"TP(?![a-zA-Z])", "TP"),
    (r"ALB/GLB(?![a-zA-Z])", "ALB/GLB"),
    # fmt: on
]

_COMBINED_PATTERNS = _CHINESE_PATTERNS + _EN_ABBREV_PATTERNS


# ----------------------------------------------------------------------
# Unit conversion factors (for reference in comparison stage)
# ----------------------------------------------------------------------
UNIT_CONVERSIONS: dict[str, tuple[float, str]] = {
    # mg/dL <-> mmol/L for glucose
    "GLU_mg_dL_to_mmol_L": (0.0555, "mmol/L"),
    "GLU_mmol_L_to_mg_dL": (18.018, "mg/dL"),
    # creatinine mg/dL <-> μmol/L
    "Cr_mg_dL_to_umol_L": (88.4, "μmol/L"),
    "Cr_umol_L_to_mg_dL": (0.0113, "mg/dL"),
}


# ----------------------------------------------------------------------
# Core NER function
# ----------------------------------------------------------------------
def extract_test_item(text: str) -> list[TestItem]:
    """
    Extract lab test items from raw text.
    Returns list of TestItem with ner_confidence scored.
    """
    if not text or not text.strip():
        return []

    seen: set[str] = set()
    items: list[TestItem] = []

    # Phase 1: regex extraction
    for pattern, canonical in _COMBINED_PATTERNS:
        regex = re.compile(pattern, re.IGNORECASE)
        for m in regex.finditer(text):
            matched_text = m.group()
            # Normalize to canonical name (preserve mixed case for known abbrevs)
            # Try mixed-case key first, then upper-case fallback
            normalized = LAB_ALIAS_MAP.get(canonical) or LAB_ALIAS_MAP.get(canonical.upper(), canonical)
            if normalized in seen:
                continue
            seen.add(normalized)
            items.append(
                TestItem(
                    name=matched_text,
                    normalized_name=normalized,
                    ner_confidence=0.8,
                    source_text=text[:80],
                )
            )

    # Phase 2: fuzzy disambiguation via LLM (if multiple candidates)
    if len(items) > 1:
        items = _llm_disambiguate(text, items)

    # If nothing found, return empty list (caller handles)
    return items


def _llm_disambiguate(text: str, items: list[TestItem]) -> list[TestItem]:
    """
    Call LLM to resolve ambiguous matches.
    Falls back to rule-based scoring when LLM unavailable.
    """
    # Try to use LLM API if configured
    api_key = os.getenv("LLM_API_KEY")
    api_base = os.getenv("LLM_API_BASE", "http://localhost:11434/v1")

    if not api_key:
        # No API key - use mock disambiguation (rule-based fallback)
        return _rule_fallback_disambiguate(items)

    try:
        import httpx

        # Build prompt for disambiguation
        names_str = ", ".join(set(item.normalized_name for item in items))
        prompt = (
            f"Given this clinical text, which lab test abbreviations are actually referenced? "
            f"Text: {text}\nCandidates: {names_str}\n"
            f"Return JSON array of confirmed abbreviations, e.g. [\"GLU\",\"ALT\"]"
        )

        with httpx.Client(timeout=10.0) as client:
            response = client.post(
                f"{api_base}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": os.getenv("LLM_MODEL", "llama3"),
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                },
            )

        if response.status_code == 200:
            content = response.json()["choices"][0]["message"]["content"]
            # Parse JSON array from response
            import json

            confirmed = json.loads(content)
            if isinstance(confirmed, list):
                confirmed_set = {str(x).strip().upper() for x in confirmed}
                for item in items:
                    if item.normalized_name.upper() in confirmed_set:
                        item.ner_confidence = 0.6
                    else:
                        item.ner_confidence = 0.3
        else:
            # LLM call failed - fallback
            items = _rule_fallback_disambiguate(items)

    except Exception:
        # Any exception (network, parse, etc.) - fallback
        items = _rule_fallback_disambiguate(items)

    return items


def _rule_fallback_disambiguate(items: list[TestItem]) -> list[TestItem]:
    """
    Rule-based fallback when LLM unavailable.
    Keeps first-found for each canonical name, reduces confidence for duplicates.
    """
    # Already deduplicated in extract_test_item, so just adjust confidence
    for item in items:
        # All regex matches get 0.8; LLM disambiguation would give 0.6
        # Rule fallback keeps 0.8 for unique entries, reduces to 0.5 for ambiguous
        # Here items are already deduped by canonical name, so keep 0.8
        pass
    return items


def normalize_item_name(name: str) -> str:
    """
    Normalize a lab test name to canonical form.
    Handles aliases, case, and whitespace.
    """
    if not name:
        return ""

    normalized = name.strip()
    # Check alias map first
    if normalized.upper() in LAB_ALIAS_MAP:
        return LAB_ALIAS_MAP[normalized.upper()]
    # Try to find canonical in reverse alias map
    for abbrev, canonical in LAB_ALIAS_MAP.items():
        if normalized.upper() == abbrev.upper():
            return canonical
    # Return upper-cased original
    return normalized.upper()


def extract_from_text(text: str) -> list[TestItem]:
    """
    Public API - extract TestItems from text.
    Convenience wrapper around extract_test_item.
    """
    return extract_test_item(text)