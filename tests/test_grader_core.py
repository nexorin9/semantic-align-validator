"""impactGrader 核心模块测试：高频高影响、低频低影响、边界异常场景"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

from grader.frequencyCalc import calculate_frequency, get_frequency_dict, HIGH_THRESHOLD, MEDIUM_THRESHOLD
from grader.impactLevel import assess_impact, grade_discrepancies
from grader.grader import grade, get_summary, combine_impact
from src.shared.types import TestItem, Discrepancy, DiscrepancyType, SystemType, ImpactLevel


class TestFrequencyCalc:
    """频率计算测试"""

    def test_empty_list(self):
        assert calculate_frequency([]) == []

    def test_single_occurrence_low(self):
        items = [TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0)]
        result = calculate_frequency(items)
        assert len(result) == 1
        assert result[0]["band"] == "low"

    def test_five_occurrences_high(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
        ]
        result = calculate_frequency(items)
        assert result[0]["band"] == "high"
        assert result[0]["count"] == 5

    def test_three_occurrences_medium(self):
        items = [
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=1.0),
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=1.0),
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=1.0),
        ]
        result = calculate_frequency(items)
        assert result[0]["band"] == "medium"
        assert result[0]["count"] == 3

    def test_normalized_name_counting(self):
        """同一项目不同大小写应归并"""
        items = [
            TestItem(name="glu", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="Glu", normalized_name="GLU", ner_confidence=1.0),
        ]
        result = calculate_frequency(items)
        assert len(result) == 1
        assert result[0]["count"] == 3

    def test_multiple_items_different_frequency(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=1.0),
        ]
        result = {r["item_name"]: r["band"] for r in calculate_frequency(items)}
        assert result["GLU"] == "medium"
        assert result["ALT"] == "low"


class TestImpactLevel:
    """影响级别评估测试"""

    def test_global_impact_three_systems(self):
        """≥3个系统受影响 → HIGH"""
        d = Discrepancy(
            item_name="GLU",
            affected_systems=[SystemType.HIS, SystemType.LIS, SystemType.EMR],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        assert assess_impact(d) == ImpactLevel.HIGH

    def test_global_impact_insurance(self):
        """涉及INSURANCE → MEDIUM（即使只有2个系统）"""
        d = Discrepancy(
            item_name="GLU",
            affected_systems=[SystemType.HIS, SystemType.INSURANCE],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        assert assess_impact(d) == ImpactLevel.MEDIUM

    def test_local_impact_single_system(self):
        """仅1个系统受影响 → LOW"""
        d = Discrepancy(
            item_name="GLU",
            affected_systems=[SystemType.LIS],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        assert assess_impact(d) == ImpactLevel.LOW

    def test_two_systems_medium(self):
        """2个系统（无INSURANCE）→ MEDIUM"""
        d = Discrepancy(
            item_name="GLU",
            affected_systems=[SystemType.HIS, SystemType.LIS],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        assert assess_impact(d) == ImpactLevel.MEDIUM


class TestGrader:
    """完整分级流水线测试"""

    def test_no_discrepancies_returns_empty(self):
        items = [TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0)]
        result = grade(items, [])
        assert result == []

    def test_high_freq_high_impact(self):
        """高频(5+) + HIGH影响 → HIGH"""
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
        ]
        discrepancies = [
            Discrepancy(
                item_name="GLU",
                affected_systems=[SystemType.HIS, SystemType.LIS, SystemType.EMR],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.HIGH,
            )
        ]
        result = grade(items, discrepancies)
        assert len(result) == 1
        assert result[0]["impact"] == ImpactLevel.HIGH

    def test_low_freq_low_impact(self):
        """低频(1次) + LOW影响 → LOW"""
        items = [
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=1.0),
        ]
        discrepancies = [
            Discrepancy(
                item_name="ALT",
                affected_systems=[SystemType.LIS],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.LOW,
            )
        ]
        result = grade(items, discrepancies)
        assert len(result) == 1
        assert result[0]["impact"] == ImpactLevel.LOW

    def test_medium_freq_medium_impact(self):
        """中频(3次) + 2系统 → MEDIUM"""
        items = [
            TestItem(name="AST", normalized_name="AST", ner_confidence=1.0),
            TestItem(name="AST", normalized_name="AST", ner_confidence=1.0),
            TestItem(name="AST", normalized_name="AST", ner_confidence=1.0),
        ]
        discrepancies = [
            Discrepancy(
                item_name="AST",
                affected_systems=[SystemType.HIS, SystemType.LIS],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.MEDIUM,
            )
        ]
        result = grade(items, discrepancies)
        assert len(result) == 1
        assert result[0]["impact"] == ImpactLevel.MEDIUM

    def test_boundary_one_occurrence(self):
        """边界：出现1次 → low frequency"""
        items = [TestItem(name="Cr", normalized_name="Cr", ner_confidence=1.0)]
        freq_dict = get_frequency_dict(items)
        assert freq_dict.get("Cr") == 1
        result = calculate_frequency(items)
        assert result[0]["band"] == "low"

    def test_boundary_five_occurrences(self):
        """边界：出现5次 → high frequency"""
        items = [
            TestItem(name="HbA1c", normalized_name="HbA1c", ner_confidence=1.0),
        ] * 5
        result = calculate_frequency(items)
        assert result[0]["band"] == "high"


class TestCombineImpact:
    """频率×影响组合矩阵测试"""

    def test_high_freq_high_base(self):
        assert combine_impact("high", ImpactLevel.HIGH) == ImpactLevel.HIGH

    def test_low_freq_low_base(self):
        assert combine_impact("low", ImpactLevel.LOW) == ImpactLevel.LOW

    def test_medium_preserves_base(self):
        assert combine_impact("medium", ImpactLevel.HIGH) == ImpactLevel.HIGH
        assert combine_impact("medium", ImpactLevel.MEDIUM) == ImpactLevel.MEDIUM


class TestSummary:
    """摘要统计测试"""

    def test_summary_counts(self):
        items = [
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
        ] * 5
        discrepancies = [
            Discrepancy(
                item_name="GLU",
                affected_systems=[SystemType.HIS, SystemType.LIS, SystemType.EMR],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.HIGH,
            )
        ]
        assessments = grade(items, discrepancies)
        summary = get_summary(assessments)
        assert summary["high"] == 1
        assert summary["medium"] == 0
        assert summary["low"] == 0