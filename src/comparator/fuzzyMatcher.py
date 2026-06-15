"""模糊匹配引擎：Levenshtein 距离 + 别名相似度 + 单位换算。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


# ---------------------------------------------------------------------------
# 单位换算表（用于识别含单位的检验项目名称变体）
# ---------------------------------------------------------------------------
# key: 标准化后的单位字符串，value: 换算系数（相对于基准单位）
# 血糖：mg/dL × 0.0555 = mmol/L
# 血脂：g/dL × 10 = g/L
_UNIT_CONVERSIONS: dict[str, tuple[str, float]] = {
    # 血糖：mg/dL × 0.0555 = mmol/L
    "mg/dl": ("mmol/l", 0.0555),
    "mmol/l": ("mg/dl", 18.0182),
    # 血脂：g/dL × 10 = g/L
    "g/dl": ("g/l", 10.0),
    "g/l": ("g/dl", 0.1),
    # 肌酐：μmol/L → mg/dL（肌酐）
    "μmol/l": ("mg/dl", 0.0113),
    "umol/l": ("mg/dl", 0.0113),
    "mg/dl_空腹": ("mmol/l", 0.0555),
    "空腹血糖": ("mmol/l", 0.0555),
    # 扩展单位换算（边界覆盖）
    "mmol/l_空腹": ("mg/dl", 18.0182),
    "空腹": ("mmol/l", 0.0555),
    "mmol/l(空腹)": ("mg/dl", 18.0182),
    "mg/dl(空腹)": ("mmol/l", 0.0555),
}


def _extract_unit(name: str) -> tuple[str, str]:
    """从检验项目名称中分离出项目名和单位部分。返回 (项目名, 单位)。"""
    m = re.search(r"[\(（]*(mg\/dl|mmol\/l|g\/dl|g\/l|μmol\/l|umol\/l)[\)）]*", name, re.IGNORECASE)
    if m:
        unit_part = m.group(1).lower().replace("μ", "u")
        base_name = name[: m.start()] + name[m.end():]
        base_name = re.sub(r"[\(（甜美））\s]", "", base_name)
        return base_name, unit_part
    return name, ""


def _extract_unit_bare(name: str) -> tuple[str, str]:
    """从检验项目名称中提取单位，支持裸单位（无括号）。返回 (项目名, 单位)。"""
    # 带括号的单位：血糖(mmol/L) → 血糖, mmol/L
    m = re.search(r"[\(（](mg\/dl|mmol\/l|g\/dl|g\/l|μmol\/l|umol\/l)[\)）]", name, re.IGNORECASE)
    if m:
        unit_part = m.group(1).lower().replace("μ", "u")
        base_name = name[:m.start()] + name[m.end():]
        base_name = re.sub(r"[\(（甜美））\s]", "", base_name)
        return base_name, unit_part
    # 裸单位：血糖 mmol/L → 血糖, mmol/L（单位在字符串末尾）
    m2 = re.search(
        r"(mg\/dl|mmol\/l|g\/dl|g\/l|μmol\/l|umol\/l)$", name, re.IGNORECASE
    )
    if m2:
        unit_part = m2.group(1).lower().replace("μ", "u")
        base_name = re.sub(r"(mg\/dl|mmol\/l|g\/dl|g\/l|μmol\/l|umol\/l)\s*$", "", name, flags=re.IGNORECASE)
        base_name = re.sub(r"[\(（甜美））\s]", "", base_name)
        return base_name, unit_part
    return name, ""


@dataclass
class MatchResult:
    """单次匹配结果。"""
    dict_entry_name: str          # 命中的字典条目名称
    similarity: float             # 相似度 [0.0, 1.0]
    match_type: str               # exact | fuzzy | alias | unit_conv


# 中文常见别名表（院内业务常用别名 ↔ 标准名）
_ALIAS_MAP: dict[str, str] = {
    "空腹血糖": "GLU-Fasting",
    "血糖（空腹）": "GLU-Fasting",
    "餐后血糖": "GLU-PP",
    "血糖（餐后）": "GLU-PP",
    "糖化血红蛋白": "HbA1c",
    "血红蛋白A1c": "HbA1c",
    "谷丙转氨酶": "ALT",
    "丙氨酸氨基转移酶": "ALT",
    "谷草转氨酶": "AST",
    "天门冬氨酸氨基转移酶": "AST",
    "肌酐": "Cr",
    "血清肌酐": "Cr",
    "总胆固醇": "TC",
    "总甘油三酯": "TG",
    "高密度脂蛋白": "HDL",
    "低密度脂蛋白": "LDL",
    "血尿素氮": "BUN",
    "尿素氮": "BUN",
    # 扩展别名（边界覆盖）
    "血糖": "GLU-Fasting",
    "空腹": "GLU-Fasting",
    "糖化": "HbA1c",
    "转氨酶": "ALT",
    "胆固醇": "TC",
    "甘油三酯": "TG",
    "尿素": "BUN",
    "尿糖": "GLU-PP",
}


def _normalize(s: str) -> str:
    """标准化字符串：统一小写、去除空格、移除括号内容。"""
    s = s.lower()
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"[（()].*?[）)]", "", s)
    return s


def _levenshtein_ratio(a: str, b: str) -> float:
    """计算两个字符串的编辑距离相似度。"""
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0

    len_a, len_b = len(a), len(b)
    # 空间优化：一行 DP
    prev = list(range(len_b + 1))
    curr = [0] * (len_b + 1)

    for i in range(1, len_a + 1):
        curr[0] = i
        for j in range(1, len_b + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev, curr = curr, prev

    max_len = max(len_a, len_b)
    return 1.0 - prev[len_b] / max_len if max_len > 0 else 1.0


def fuzzy_match(query: str, target: str, threshold: float = 0.8) -> Optional[MatchResult]:
    """
    对 query 和 target 做模糊匹配。
    匹配顺序：单位换算 → 精确匹配 → 别名匹配 → 编辑距离。
    threshold 以下返回 None。
    """
    # 单位换算优先检查：query 含单位但 target 不含（或单位不同），且 base name 相同或高度相似
    q_base, q_unit = _extract_unit(query)
    if not q_unit:
        q_base, q_unit = _extract_unit_bare(query)
    if q_unit:
        t_base, t_unit = _extract_unit(target)
        if not t_unit:
            t_base, t_unit = _extract_unit_bare(target)
        q_base_norm = _normalize(q_base)
        t_base_norm = _normalize(t_base)
        # base name 完全相同、或互为前缀（GLU ↔ GLU-Fasting）、或 Levenshtein 相似度 >= 0.55
        base_match = (
            q_base_norm == t_base_norm
            or q_base_norm.startswith(t_base_norm)
            or t_base_norm.startswith(q_base_norm)
            or _levenshtein_ratio(q_base_norm, t_base_norm) >= 0.55
        )
        if base_match and q_unit != t_unit:
            conv_key = q_unit if q_unit in _UNIT_CONVERSIONS else t_unit
            if conv_key in _UNIT_CONVERSIONS:
                target_unit, _ = _UNIT_CONVERSIONS[conv_key]
                # target_unit == t_unit: both have units and they match conversion
                # t_unit == "": target has no unit but query has convertible unit → allow match
                if target_unit == t_unit or t_unit == "":
                    return MatchResult(dict_entry_name=target, similarity=0.92, match_type="unit_conv")
            reverse_key = t_unit if t_unit in _UNIT_CONVERSIONS else q_unit
            if reverse_key in _UNIT_CONVERSIONS:
                reverse_target_unit, _ = _UNIT_CONVERSIONS[reverse_key]
                if reverse_target_unit == q_unit or q_unit == "":
                    return MatchResult(dict_entry_name=target, similarity=0.92, match_type="unit_conv")

    q_norm = _normalize(query)
    t_norm = _normalize(target)

    # 精确匹配（标准化后）
    if q_norm == t_norm:
        return MatchResult(dict_entry_name=target, similarity=1.0, match_type="exact")

    # 别名匹配（query → 标准名）
    if q_norm in _ALIAS_MAP and _normalize(_ALIAS_MAP[q_norm]) == t_norm:
        return MatchResult(dict_entry_name=target, similarity=0.95, match_type="alias")

    # 别名匹配（反向：target 是 query 的别名 → 查询反向别名表）
    if t_norm in _ALIAS_MAP and _normalize(_ALIAS_MAP[t_norm]) == q_norm:
        return MatchResult(dict_entry_name=target, similarity=0.95, match_type="alias")

    # 编辑距离
    ratio = _levenshtein_ratio(q_norm, t_norm)
    if ratio >= threshold:
        return MatchResult(dict_entry_name=target, similarity=round(ratio, 3), match_type="fuzzy")

    return None


def find_best_match(query: str, candidates: list[str], threshold: float = 0.8) -> Optional[MatchResult]:
    """在候选列表中找到与 query 最相似的条目。"""
    best: Optional[MatchResult] = None
    for candidate in candidates:
        result = fuzzy_match(query, candidate, threshold)
        if result and (best is None or result.similarity > best.similarity):
            best = result
    return best