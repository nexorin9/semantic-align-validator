"""dictComparator 核心模块测试：精确匹配、模糊匹配（阈值0.8）、无匹配、字典为空。"""
from __future__ import annotations

import csv
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

SRC = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

from comparator.csv_reader import DictEntry, read_dict_csv
from comparator.fuzzyMatcher import find_best_match, fuzzy_match
from comparator.diffMatrix import DiffMatrix, MatchedItem
from comparator.comparator import compare, ComparatorError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def valid_dict_csv():
    """含4个检验项目 × 4系统编码的 CSV。"""
    content = (
        "name,his_code,lis_code,emr_code,insurance_code,unit,ref_range\n"
        "GLU-Fasting,HIS001,LIS001,EMR001,INS001,mmol/L,3.9-6.1\n"
        "HbA1c,HIS002,LIS002,EMR002,INS002,%,4.0-6.0\n"
        "ALT,HIS003,LIS003,EMR003,INS003,U/L,9-50\n"
        "Cr,HIS004,LIS004,EMR004,INS004,μmol/L,44-97\n"
    )
    with TemporaryDirectory() as tmpdir:
        p = Path(tmpdir) / "dict.csv"
        p.write_text(content, encoding="utf-8-sig")
        yield p


@pytest.fixture
def empty_dict_csv():
    """空字典 CSV（仅有表头）。"""
    content = "name,his_code,lis_code,emr_code,insurance_code\n"
    with TemporaryDirectory() as tmpdir:
        p = Path(tmpdir) / "empty.csv"
        p.write_text(content, encoding="utf-8")
        yield p


@pytest.fixture
def dict_csv_with_duplicates():
    """含重复编码的 CSV。"""
    content = (
        "name,his_code,lis_code,emr_code,insurance_code\n"
        "GLU-Fasting,HIS001,LIS001,EMR001,INS001\n"
        "GLU-PP,HIS001,LIS002,EMR002,INS002\n"   # his_code 重复
    )
    with TemporaryDirectory() as tmpdir:
        p = Path(tmpdir) / "dup.csv"
        p.write_text(content, encoding="utf-8-sig")
        yield p


# ---------------------------------------------------------------------------
# csv_reader
# ---------------------------------------------------------------------------

class TestCsvReader:
    def test_read_valid(self, valid_dict_csv):
        result = read_dict_csv(valid_dict_csv)
        assert len(result.entries) == 4
        assert result.errors == []
        assert result.entries[0].name == "GLU-Fasting"
        assert result.entries[0].his_code == "HIS001"

    def test_read_empty(self, empty_dict_csv):
        result = read_dict_csv(empty_dict_csv)
        assert len(result.entries) == 0

    def test_file_not_found(self):
        result = read_dict_csv("/nonexistent/path.csv")
        assert len(result.entries) == 0
        assert any("不存在" in e for e in result.errors)

    def test_missing_name_column(self):
        content = "his_code,lis_code\nHIS001,LIS001\n"
        with TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "no_name.csv"
            p.write_text(content, encoding="utf-8")
            result = read_dict_csv(p)
            assert len(result.entries) == 0
            assert any("name" in e.lower() for e in result.errors)

    def test_duplicate_code_detected(self, dict_csv_with_duplicates):
        result = read_dict_csv(dict_csv_with_duplicates)
        assert any("重复" in e for e in result.errors)


# ---------------------------------------------------------------------------
# fuzzyMatcher
# ---------------------------------------------------------------------------

class TestFuzzyMatcher:
    def test_exact_match(self):
        r = fuzzy_match("GLU-Fasting", "GLU-Fasting")
        assert r is not None
        assert r.similarity == 1.0
        assert r.match_type == "exact"

    def test_fuzzy_match_above_threshold(self):
        r = fuzzy_match("GLU-Fastng", "GLU-Fasting", threshold=0.8)
        assert r is not None
        assert r.similarity >= 0.8

    def test_fuzzy_match_below_threshold(self):
        r = fuzzy_match("GLU-Fastng", "GLU-Fasting", threshold=0.95)
        assert r is None

    def test_alias_match(self):
        r = fuzzy_match("空腹血糖", "GLU-Fasting", threshold=0.8)
        assert r is not None
        assert r.match_type == "alias"

    def test_find_best_match(self):
        candidates = ["GLU-Fasting", "HbA1c", "ALT", "Cr"]
        r = find_best_match("空腹血糖", candidates, threshold=0.8)
        assert r is not None
        assert r.dict_entry_name == "GLU-Fasting"

    def test_no_match(self):
        r = find_best_match("UNKNOWN_ITEM", ["GLU-Fasting", "HbA1c"], threshold=0.8)
        assert r is None


# ---------------------------------------------------------------------------
# comparator main
# ---------------------------------------------------------------------------

class TestComparator:
    def test_all_matched(self, valid_dict_csv):
        items = ["GLU-Fasting", "HbA1c", "ALT", "Cr"]
        matrix = compare(items, valid_dict_csv, fuzzy_threshold=0.8)
        assert len(matrix.matched_items) == 4
        assert len(matrix.unmatched_items) == 0

    def test_fuzzy_match_recall(self, valid_dict_csv):
        """别名/缩写在阈值0.8时应被模糊匹配召回。"""
        items = ["空腹血糖", "糖化血红蛋白"]
        matrix = compare(items, valid_dict_csv, fuzzy_threshold=0.8)
        # 模糊匹配或别名匹配至少有一个命中
        assert len(matrix.unmatched_items) < 2

    def test_unmatched_items(self, valid_dict_csv):
        items = ["GLU-Fasting", "UNKNOWN-X", "HbA1c"]
        matrix = compare(items, valid_dict_csv, fuzzy_threshold=0.8)
        assert "UNKNOWN-X" in matrix.unmatched_items
        assert len(matrix.matched_items) == 2

    def test_empty_dict_returns_empty_matrix(self, empty_dict_csv):
        """空字典 CSV（仅有表头）返回空的 matched_items，不抛异常。"""
        items = ["GLU-Fasting"]
        matrix = compare(items, empty_dict_csv, fuzzy_threshold=0.8)
        assert len(matrix.matched_items) == 0
        assert matrix.unmatched_items == ["GLU-Fasting"]

    def test_empty_ai_items(self, valid_dict_csv):
        matrix = compare([], valid_dict_csv, fuzzy_threshold=0.8)
        assert matrix.total_discrepancies == 0
        assert len(matrix.matched_items) == 0

    def test_cross_system_discrepancies(self, valid_dict_csv):
        """所有4个项目在4个系统均有编码，不应有 missing 差异。"""
        items = ["GLU-Fasting", "HbA1c", "ALT", "Cr"]
        matrix = compare(items, valid_dict_csv, fuzzy_threshold=0.8)
        # 无跨系统 missing，因为所有条目所有编码列都有值
        assert all(d.discrepancy_type != "missing" for d in matrix.cross_system_discrepancies)

    def test_threshold_08_strict(self, valid_dict_csv):
        """阈值0.8：过度变形的名称应无法匹配。"""
        items = ["GLU-XXXXXXXX"]
        matrix = compare(items, valid_dict_csv, fuzzy_threshold=0.8)
        assert len(matrix.unmatched_items) == 1