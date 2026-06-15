"""Tests for ner_engine.py."""
import pytest

from src.extractor.ner_engine import (
    extract_test_item,
    normalize_item_name,
    extract_from_text,
    LAB_ALIAS_MAP,
)


class TestExactMatch:
    """Exact/abbreviation match scenarios."""

    def test_exact_abbrev_upper(self):
        items = extract_test_item("GLU: 5.4 mmol/L")
        assert len(items) == 1
        assert items[0].normalized_name == "GLU"
        assert items[0].ner_confidence == 0.8

    def test_exact_abbrev_lower(self):
        items = extract_test_item("glu: 5.4")
        assert len(items) == 1
        assert items[0].normalized_name == "GLU"

    def test_exact_hba1c(self):
        items = extract_test_item("HbA1c: 6.2%")
        assert len(items) == 1
        assert items[0].normalized_name == "HbA1c"

    def test_exact_alt(self):
        items = extract_test_item("ALT升高: 85 U/L")
        assert len(items) == 1
        assert items[0].normalized_name == "ALT"

    def test_exact_ast(self):
        items = extract_test_item("AST: 42 U/L")
        assert len(items) == 1
        assert items[0].normalized_name == "AST"

    def test_exact_creatinine_cr(self):
        items = extract_test_item("Cr: 88 μmol/L")
        assert len(items) == 1
        assert items[0].normalized_name == "Cr"

    def test_exact_bun(self):
        items = extract_test_item("BUN: 6.8 mg/dL")
        assert len(items) == 1
        assert items[0].normalized_name == "BUN"

    def test_exact_tc(self):
        items = extract_test_item("TC: 4.2 mmol/L")
        assert len(items) == 1
        assert items[0].normalized_name == "TC"

    def test_exact_tg(self):
        items = extract_test_item("TG: 1.7 mmol/L")
        assert len(items) == 1
        assert items[0].normalized_name == "TG"

    def test_exact_hdl(self):
        items = extract_test_item("HDL: 1.4 mmol/L")
        assert len(items) == 1
        assert items[0].normalized_name == "HDL"

    def test_exact_ldl(self):
        items = extract_test_item("LDL: 2.8 mmol/L")
        assert len(items) == 1
        assert items[0].normalized_name == "LDL"

    def test_exact_lipid_panel_all(self):
        items = extract_test_item("TC 4.2, TG 1.7, HDL 1.4, LDL 2.8")
        names = {item.normalized_name for item in items}
        assert names == {"TC", "TG", "HDL", "LDL"}


class TestChineseMatch:
    """Chinese name match scenarios."""

    def test_chinese_gaokang(self):
        items = extract_test_item("空腹血糖升高: 7.2 mmol/L")
        assert len(items) == 1
        assert items[0].normalized_name == "GLU"

    def test_chinese_alt(self):
        items = extract_test_item("谷丙转氨酶 ALT 升高")
        assert len(items) == 1
        assert items[0].normalized_name == "ALT"

    def test_chinese_ast(self):
        items = extract_test_item("谷草转氨酶 AST 正常")
        assert len(items) == 1
        assert items[0].normalized_name == "AST"

    def test_chinese_ch(self):
        items = extract_test_item("总胆固醇偏高")
        assert len(items) == 1
        assert items[0].normalized_name == "TC"

    def test_chinese_tg(self):
        items = extract_test_item("甘油三酯升高")
        assert len(items) == 1
        assert items[0].normalized_name == "TG"

    def test_chinese_hdl(self):
        items = extract_test_item("高密度脂蛋白偏低")
        assert len(items) == 1
        assert items[0].normalized_name == "HDL"

    def test_chinese_ldl(self):
        items = extract_test_item("低密度脂蛋白偏高")
        assert len(items) == 1
        assert items[0].normalized_name == "LDL"

    def test_chinese_lab_panel(self):
        items = extract_test_item(
            "空腹血糖6.8 mmol/L，糖化血红蛋白5.9%，"
            "谷丙转氨酶ALT 38 U/L，谷草转氨酶AST 35 U/L，"
            "肌酐Cr 78 μmol/L，尿素氮BUN 5.6 mg/dL，"
            "总胆固醇TC 4.3 mmol/L，甘油三酯TG 1.5 mmol/L，"
            "高密度脂蛋白HDL 1.6 mmol/L，低密度脂蛋白LDL 2.4 mmol/L"
        )
        names = {item.normalized_name for item in items}
        expected = {"GLU", "HbA1c", "ALT", "AST", "Cr", "BUN", "TC", "TG", "HDL", "LDL"}
        assert names == expected, f"Missing: {expected - names}"


class TestFuzzyMatch:
    """Fuzzy/abbreviation variants."""

    def test_fuzzy_glu_fasting(self):
        items = extract_test_item("GLU-Fasting: 5.4")
        assert len(items) == 1
        assert items[0].normalized_name == "GLU"

    def test_fuzzy_glu_aliases(self):
        items = extract_test_item("FPG 5.4, FBG 5.4")
        names = {item.normalized_name for item in items}
        assert names == {"GLU"}

    def test_fuzzy_hdl_c(self):
        items = extract_test_item("HDL-C: 1.4")
        assert len(items) == 1
        assert items[0].normalized_name == "HDL"

    def test_fuzzy_alt_gpt(self):
        items = extract_test_item("GPT 42")
        assert len(items) == 1
        assert items[0].normalized_name == "ALT"

    def test_fuzzy_ast_got(self):
        items = extract_test_item("GOT 38")
        assert len(items) == 1
        assert items[0].normalized_name == "AST"


class TestDeduplication:
    """Duplicate and alias handling."""

    def test_no_duplicate_same_abbrev(self):
        items = extract_test_item("GLU 5.4, GLU 6.2, GLU 7.0")
        assert len(items) == 1
        assert items[0].normalized_name == "GLU"

    def test_no_duplicate_alias(self):
        items = extract_test_item("空腹血糖7.2, GLU 7.2, FPG 7.2")
        assert len(items) == 1
        assert items[0].normalized_name == "GLU"

    def test_no_duplicate_chinese_english(self):
        items = extract_test_item("谷丙转氨酶ALT升高")
        assert len(items) == 1
        assert items[0].normalized_name == "ALT"


class TestEdgeCases:
    """Edge case handling."""

    def test_empty_string(self):
        items = extract_test_item("")
        assert items == []

    def test_whitespace_only(self):
        items = extract_test_item("   \n\t  ")
        assert items == []

    def test_no_match(self):
        items = extract_test_item("这是一个无关的句子，没有检验项目")
        assert items == []

    def test_none_input(self):
        items = extract_test_item(None)
        assert items == []

    def test_numeric_text_no_abbrev(self):
        items = extract_test_item("12345.67")
        assert items == []

    def test_mixed_meaningless_text(self):
        items = extract_test_item("患者一般情况可，无特殊不适")
        assert items == []


class TestNormalize:
    """normalize_item_name function."""

    def test_normalize_abbrev(self):
        assert normalize_item_name("GLU") == "GLU"

    def test_normalize_chinese(self):
        assert normalize_item_name("空腹血糖") == "GLU"

    def test_normalize_alias(self):
        assert normalize_item_name("FPG") == "GLU"

    def test_normalize_case(self):
        assert normalize_item_name("glu") == "GLU"

    def test_normalize_empty(self):
        assert normalize_item_name("") == ""

    def test_normalize_unknown(self):
        # Unknown should return upper-cased original
        assert normalize_item_name("XYZ") == "XYZ"


class TestConfidenceScoring:
    """Confidence score assignment."""

    def test_regex_match_confidence(self):
        items = extract_test_item("GLU: 5.4")
        assert len(items) == 1
        assert items[0].ner_confidence == 0.8

    def test_multiple_items_confidence(self):
        items = extract_test_item(
            "空腹血糖7.2 mmol/L，糖化血红蛋白5.9%，ALT 38 U/L"
        )
        assert len(items) == 3
        for item in items:
            assert item.ner_confidence in (0.8, 0.6, 0.3)


class TestExtractFromText:
    """Convenience API wrapper."""

    def test_extract_from_text_basic(self):
        items = extract_from_text("GLU 5.4, ALT 38")
        assert len(items) >= 1
        assert any(item.normalized_name == "GLU" for item in items)