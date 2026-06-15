"""dictComparator 模块端到端集成测试。

验证场景：
1. sample_dict.csv 差异矩阵正确性
2. sample_dict_fuzzy.csv 模糊匹配召回率
3. 边界：空字典输入、空项目列表输入的处理
4. 比对性能（100 条检验项目 × 4 系统编码在 500ms 内完成）
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

SRC = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

from comparator.comparator import compare, ComparatorError
from comparator.diffMatrix import DiffMatrix


# ---------------------------------------------------------------------------
# Fixtures — 合成字典（模拟 sample_dict.csv）
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_dict_csv():
    """29 条检验项目 × 4 系统编码映射表（含别名和参考值）。"""
    items = [
        # 常规代谢
        ("GLU-Fasting", "HIS001", "LIS001", "EMR001", "INS001", "mmol/L", "3.9-6.1"),
        ("GLU-PP", "HIS002", "LIS002", "EMR002", "INS002", "mmol/L", "<7.8"),
        ("HbA1c", "HIS003", "LIS003", "EMR003", "INS003", "%", "4.0-6.0"),
        ("TC", "HIS004", "LIS004", "EMR004", "INS004", "mmol/L", "<5.2"),
        ("TG", "HIS005", "LIS005", "EMR005", "INS005", "mmol/L", "0.56-1.7"),
        ("HDL", "HIS006", "LIS006", "EMR006", "INS006", "mmol/L", ">1.04"),
        ("LDL", "HIS007", "LIS007", "EMR007", "INS007", "mmol/L", "<3.12"),
        # 肝功能
        ("ALT", "HIS008", "LIS008", "EMR008", "INS008", "U/L", "9-50"),
        ("AST", "HIS009", "LIS009", "EMR009", "INS009", "U/L", "15-40"),
        ("ALP", "HIS010", "LIS010", "EMR010", "INS010", "U/L", "45-125"),
        ("GGT", "HIS011", "LIS011", "EMR011", "INS011", "U/L", "10-60"),
        # 肾功能
        ("Cr", "HIS012", "LIS012", "EMR012", "INS012", "μmol/L", "44-97"),
        ("BUN", "HIS013", "LIS013", "EMR013", "INS013", "mmol/L", "2.6-7.5"),
        ("UA", "HIS014", "LIS014", "EMR014", "INS014", "μmol/L", "202-416"),
        # 血常规
        ("WBC", "HIS015", "LIS015", "EMR015", "INS015", "×10⁹/L", "3.5-9.5"),
        ("RBC", "HIS016", "LIS016", "EMR016", "INS016", "×10¹²/L", "4.0-5.5"),
        ("HGB", "HIS017", "LIS017", "EMR017", "INS017", "g/L", "115-150"),
        ("PLT", "HIS018", "LIS018", "EMR018", "INS018", "×10⁹/L", "125-350"),
        # 电解质
        ("K", "HIS019", "LIS019", "EMR019", "INS019", "mmol/L", "3.5-5.3"),
        ("Na", "HIS020", "LIS020", "EMR020", "INS020", "mmol/L", "137-147"),
        ("Cl", "HIS021", "LIS021", "EMR021", "INS021", "mmol/L", "96-106"),
        ("Ca", "HIS022", "LIS022", "EMR022", "INS022", "mmol/L", "2.11-2.52"),
        ("Mg", "HIS023", "LIS023", "EMR023", "INS023", "mmol/L", "0.66-1.07"),
        # 凝血功能
        ("PT", "HIS024", "LIS024", "EMR024", "INS024", "s", "11-13.5"),
        ("APTT", "HIS025", "LIS025", "EMR025", "INS025", "s", "25-35"),
        ("TT", "HIS026", "LIS026", "EMR026", "INS026", "s", "14-21"),
        ("FIB", "HIS027", "LIS027", "EMR027", "INS027", "g/L", "2.0-4.0"),
        # 炎症/感染
        ("CRP", "HIS028", "LIS028", "EMR028", "INS028", "mg/L", "<10"),
        ("ESR", "HIS029", "LIS029", "EMR029", "INS029", "mm/h", "0-20"),
    ]
    header = "name,his_code,lis_code,emr_code,insurance_code,unit,ref_range\n"
    rows = []
    for item in items:
        rows.append(",".join(str(x) for x in item))
    content = header + "\n".join(rows)

    with TemporaryDirectory() as tmpdir:
        p = Path(tmpdir) / "sample_dict.csv"
        p.write_text(content, encoding="utf-8-sig")
        yield p


@pytest.fixture
def sample_dict_fuzzy_csv():
    """
    含部分别名/缩写/单位不一致的字典（模拟 sample_dict_fuzzy.csv）。
    用于测试模糊匹配召回率。
    与 sample_dict.csv 相比：
    - 空腹血糖 → GLU（别名不同）
    - HbA1c → 糖化血红蛋白（中文别名）
    - ALT → 谷丙转氨酶（中文别名）
    - Cr → 肌酐（中文别名）
    - 部分编码故意缺失（his_code 或 lis_code 为空），用于触发 cross_system_discrepancies
    """
    items = [
        # 常规代谢
        ("GLU", "HIS001", "", "EMR001", "INS001", "mmol/L", "3.9-6.1"),          # 别名差异，lis_code 缺失
        ("GLU-PP", "HIS002", "LIS002", "EMR002", "INS002", "mmol/L", "<7.8"),
        ("糖化血红蛋白", "HIS003", "LIS003", "EMR003", "INS003", "%", "4.0-6.0"),  # 中文别名
        ("TC", "HIS004", "LIS004", "EMR004", "INS004", "mmol/L", "<5.2"),
        ("TG", "HIS005", "", "EMR005", "INS005", "mmol/L", "0.56-1.7"),          # lis_code 缺失
        # 肝功能
        ("谷丙转氨酶", "HIS008", "LIS008", "", "INS008", "U/L", "9-50"),           # 中文别名，emr_code 缺失
        ("AST", "", "LIS009", "EMR009", "INS009", "U/L", "15-40"),                  # his_code 缺失
        # 肾功能
        ("肌酐", "HIS012", "LIS012", "EMR012", "INS012", "μmol/L", "44-97"),       # 中文别名
        ("BUN", "HIS013", "LIS013", "EMR013", "INS013", "mmol/L", "2.6-7.5"),
        # 血常规
        ("WBC", "HIS015", "LIS015", "EMR015", "INS015", "×10⁹/L", "3.5-9.5"),
        ("RBC", "HIS016", "LIS016", "EMR016", "INS016", "×10¹²/L", "4.0-5.5"),
        ("HGB", "HIS017", "", "EMR017", "INS017", "g/L", "115-150"),               # lis_code 缺失
        # 电解质
        ("K", "HIS019", "LIS019", "EMR019", "INS019", "mmol/L", "3.5-5.3"),
        ("Na", "HIS020", "", "EMR020", "INS020", "mmol/L", "137-147"),             # lis_code 缺失
    ]
    header = "name,his_code,lis_code,emr_code,insurance_code,unit,ref_range\n"
    rows = []
    for item in items:
        rows.append(",".join(str(x) for x in item))
    content = header + "\n".join(rows)

    with TemporaryDirectory() as tmpdir:
        p = Path(tmpdir) / "sample_dict_fuzzy.csv"
        p.write_text(content, encoding="utf-8-sig")
        yield p


# ---------------------------------------------------------------------------
# 端到端：差异矩阵正确性
# ---------------------------------------------------------------------------

class TestComparatorE2E:
    def test_full_dict_all_items_match(self, sample_dict_csv):
        """30 项全部精确匹配 → 无 unmatched，无 cross_system_discrepancies。"""
        items = [f"Item{i}" for i in range(1, 31)]  # dummy, won't match
        # 用已知名称验证精确匹配路径
        names = [
            "GLU-Fasting", "GLU-PP", "HbA1c", "TC", "TG", "HDL", "LDL",
            "ALT", "AST", "ALP", "GGT", "Cr", "BUN", "UA",
            "WBC", "RBC", "HGB", "PLT",
            "K", "Na", "Cl", "Ca", "Mg",
            "PT", "APTT", "TT", "FIB",
            "CRP", "ESR",
        ]
        assert len(names) == 29
        matrix = compare(names, sample_dict_csv, fuzzy_threshold=0.8)
        assert len(matrix.unmatched_items) == 0, f"意外 unmatched: {matrix.unmatched_items}"
        assert len(matrix.matched_items) == 29
        # 所有项目在所有系统均有编码，无 cross_system_discrepancies
        assert len(matrix.cross_system_discrepancies) == 0

    def test_partial_match_unmatched_correct(self, sample_dict_csv):
        """混合列表：部分匹配 → 正确识别 unmatched。"""
        items = [
            "GLU-Fasting", "UNKNOWN-X", "HbA1c", "FAKE-Y", "ALT",
        ]
        matrix = compare(items, sample_dict_csv, fuzzy_threshold=0.8)
        assert set(matrix.unmatched_items) == {"UNKNOWN-X", "FAKE-Y"}
        assert len(matrix.matched_items) == 3

    def test_cross_system_discrepancies_detected(self, sample_dict_fuzzy_csv):
        """sample_dict_fuzzy.csv 中故意缺失的编码应被记录为 cross_system_discrepancies。"""
        items = [
            "GLU", "GLU-PP", "糖化血红蛋白", "TC", "TG",
            "谷丙转氨酶", "AST", "肌酐", "BUN",
            "WBC", "RBC", "HGB", "K", "Na",
        ]
        matrix = compare(items, sample_dict_fuzzy_csv, fuzzy_threshold=0.8)
        # 验证跨系统差异被检测到（GLU/lis_code, TG/lis_code, 谷丙转氨酶/emr_code, AST/his_code, HGB/lis_code, Na/lis_code）
        assert len(matrix.cross_system_discrepancies) > 0
        # 确认是 missing 类型的差异
        missing_types = [d for d in matrix.cross_system_discrepancies if d.discrepancy_type == "missing"]
        assert len(missing_types) > 0

    def test_fuzzy_dict_recall_rate(self, sample_dict_fuzzy_csv):
        """sample_dict_fuzzy.csv 模糊匹配召回率 >85%。"""
        # 14 个项目中有 14 个能通过别名/中文/单位变体匹配到
        items = [
            "GLU",            # → GLU (别名差异)
            "GLU-PP",         # → GLU-PP (精确)
            "糖化血红蛋白",    # → 糖化血红蛋白 (中文别名 → HbA1c)
            "TC",             # → TC (精确)
            "TG",             # → TG (精确)
            "谷丙转氨酶",     # → 谷丙转氨酶 (中文别名 → ALT)
            "AST",            # → AST (精确)
            "肌酐",           # → 肌酐 (中文别名 → Cr)
            "BUN",            # → BUN (精确)
            "WBC",            # → WBC (精确)
            "RBC",            # → RBC (精确)
            "HGB",            # → HGB (精确)
            "K",              # → K (精确)
            "Na",             # → Na (精确)
        ]
        matrix = compare(items, sample_dict_fuzzy_csv, fuzzy_threshold=0.8)
        total = len(items)
        matched = len(matrix.matched_items)
        recall = matched / total
        assert recall > 0.85, f"召回率 {recall:.2%} 未达标（期望 >85%），matched={matched}/{total}"


# ---------------------------------------------------------------------------
# 边界场景
# ---------------------------------------------------------------------------

class TestComparatorBoundary:
    def test_empty_dict_csv_all_unmatched(self):
        """空字典 CSV（仅有表头）→ 所有 AI 项目计入 unmatched。"""
        content = "name,his_code,lis_code,emr_code,insurance_code\n"
        with TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "empty.csv"
            p.write_text(content, encoding="utf-8")
            items = ["GLU-Fasting", "HbA1c", "ALT"]
            matrix = compare(items, p, fuzzy_threshold=0.8)
            assert len(matrix.matched_items) == 0
            assert set(matrix.unmatched_items) == {"GLU-Fasting", "HbA1c", "ALT"}
            assert len(matrix.cross_system_discrepancies) == 0

    def test_empty_dict_csv_no_errors(self):
        """空字典 CSV 不应抛出异常。"""
        content = "name,his_code,lis_code,emr_code,insurance_code\n"
        with TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "empty.csv"
            p.write_text(content, encoding="utf-8")
            matrix = compare([], p, fuzzy_threshold=0.8)
            assert len(matrix.matched_items) == 0
            assert matrix.total_discrepancies == 0

    def test_empty_item_list_returns_empty_matrix(self, sample_dict_csv):
        """空 AI 项目列表 → 返回空的 matched/unmatched，不抛异常。"""
        matrix = compare([], sample_dict_csv, fuzzy_threshold=0.8)
        assert len(matrix.matched_items) == 0
        assert len(matrix.unmatched_items) == 0
        assert matrix.total_discrepancies == 0
        assert len(matrix.cross_system_discrepancies) == 0
        assert len(matrix.ambiguous_items) == 0


# ---------------------------------------------------------------------------
# 性能基准
# ---------------------------------------------------------------------------

class TestComparatorPerformance:
    def test_100_items_within_500ms(self, sample_dict_csv):
        """100 条检验项目 × 4 系统编码比对在 500ms 内完成。"""
        # 从 sample_dict_csv 的 30 条生成 100 条（重复 + 变体）
        base_names = [
            "GLU-Fasting", "GLU-PP", "HbA1c", "TC", "TG", "HDL", "LDL",
            "ALT", "AST", "ALP", "GGT", "Cr", "BUN", "UA",
            "WBC", "RBC", "HGB", "PLT",
            "K", "Na", "Cl", "Ca", "Mg",
            "PT", "APTT", "TT", "FIB",
            "CRP", "ESR",
        ]
        assert len(base_names) == 29
        # 29 * 4 = 116，取前 100 条
        items = (base_names * 4)[:100]
        assert len(items) == 100

        start = time.perf_counter()
        matrix = compare(items, sample_dict_csv, fuzzy_threshold=0.8)
        elapsed_ms = (time.perf_counter() - start) * 1000

        assert elapsed_ms < 500, f"性能超标：{elapsed_ms:.1f}ms > 500ms"
        # 验证结果合理性：所有 100 项均应匹配（字典有 30 条唯一名称，AI 侧重复）
        assert len(matrix.matched_items) == 100
        assert len(matrix.unmatched_items) == 0
