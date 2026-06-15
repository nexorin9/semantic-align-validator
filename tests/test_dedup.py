"""Tests for dedup.py."""
import pytest
from src.shared.types import TestItem
from src.extractor.dedup import (
    normalize,
    deduplicate_items,
    dedupe_and_normalize,
    _edit_distance,
    _similarity,
)


class TestNormalize:
    """normalize function tests."""

    def test_abbrev_upper(self):
        assert normalize("GLU") == "GLU"

    def test_abbrev_lower(self):
        assert normalize("glu") == "GLU"

    def test_chinese_alias(self):
        assert normalize("空腹血糖") == "GLU"

    def test_fpg_alias(self):
        assert normalize("FPG") == "GLU"

    def test_hba1c(self):
        assert normalize("HbA1c") == "HbA1c"

    def test_alt_gpt(self):
        assert normalize("GPT") == "ALT"

    def test_unknown_passthrough(self):
        assert normalize("XYZ") == "XYZ"

    def test_unknown_lowercase(self):
        assert normalize("xyz") == "XYZ"

    def test_empty_string(self):
        assert normalize("") == ""

    def test_whitespace_stripped(self):
        assert normalize("  GLU  ") == "GLU"

    def test_with_spaces_alias(self):
        assert normalize("GLU Fasting") == "GLU"


class TestEditDistance:
    """Edit distance computation."""

    def test_identical(self):
        assert _edit_distance("GLU", "GLU") == 0

    def test_one_char_diff(self):
        assert _edit_distance("GLU", "GLX") == 1

    def test_insertion(self):
        assert _edit_distance("GLU", "GLUX") == 1

    def test_deletion(self):
        assert _edit_distance("GLUX", "GLU") == 1

    def test_substitution(self):
        # ALT vs AST: L->S = 1 substitution
        assert _edit_distance("ALT", "AST") == 1

    def test_completely_different(self):
        assert _edit_distance("GLU", "AST") == 3


class TestSimilarity:
    """Similarity score computation."""

    def test_identical(self):
        assert _similarity("GLU", "GLU") == 1.0

    def test_one_char_diff(self):
        # GLU vs GLX: edit_dist=1, max_len=3, sim=1-1/3≈0.667
        assert 0.6 < _similarity("GLU", "GLX") < 0.7

    def test_completely_different(self):
        assert _similarity("GLU", "AST") < 0.3

    def test_empty_strings(self):
        assert _similarity("", "") == 1.0


class TestDeduplicateItems:
    """deduplicate_items function tests."""

    def test_no_duplicates(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=0.8),
        ]
        result = deduplicate_items(items)
        assert len(result) == 2

    def test_exact_duplicate(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
        ]
        result = deduplicate_items(items)
        assert len(result) == 1

    def test_alias_duplicate(self):
        items = [
            TestItem(name="空腹血糖", normalized_name="GLU", ner_confidence=0.8),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
        ]
        result = deduplicate_items(items)
        assert len(result) == 1

    def test_different_confidence_keeps_higher(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.5),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
        ]
        result = deduplicate_items(items)
        assert len(result) == 1
        assert result[0].ner_confidence == 0.8

    def test_mixed_aliases_same_canonical(self):
        items = [
            TestItem(name="FPG", normalized_name="GLU", ner_confidence=0.8),
            TestItem(name="空腹血糖", normalized_name="GLU", ner_confidence=0.6),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.5),
        ]
        result = deduplicate_items(items)
        assert len(result) == 1
        assert result[0].ner_confidence == 0.8

    def test_empty_list(self):
        result = deduplicate_items([])
        assert result == []

    def test_fuzzy_merge_below_threshold(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
            TestItem(name="GLX", normalized_name="GLX", ner_confidence=0.8),
        ]
        result = deduplicate_items(items, threshold=0.85)
        assert len(result) == 2  # GLU and GLX are too different

    def test_fuzzy_merge_above_threshold(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
        ]
        result = deduplicate_items(items, threshold=0.85)
        assert len(result) == 1


class TestDedupeAndNormalize:
    """dedupe_and_normalize convenience API tests."""

    def test_normalizes_then_deduplicates(self):
        items = [
            TestItem(name="glu", normalized_name="glu", ner_confidence=0.8),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=0.8),
        ]
        result = dedupe_and_normalize(items)
        assert len(result) == 1
        assert result[0].normalized_name == "GLU"

    def test_unknown_names_pass_through(self):
        items = [
            TestItem(name="XYZ", normalized_name="XYZ", ner_confidence=0.8),
        ]
        result = dedupe_and_normalize(items)
        assert len(result) == 1
        assert result[0].normalized_name == "XYZ"

    def test_empty_input(self):
        result = dedupe_and_normalize([])
        assert result == []

    def test_chinese_alias_normalized(self):
        items = [
            TestItem(name="空腹血糖", normalized_name="空腹血糖", ner_confidence=0.8),
        ]
        result = dedupe_and_normalize(items)
        assert len(result) == 1
        assert result[0].normalized_name == "GLU"