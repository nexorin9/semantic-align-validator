"""impactGrader 端到端集成测试：频率×影响组合 + 归因 + 修复建议"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(SRC))

from grader.grader import grade, get_summary
from grader.attribution import (
    attribute_discrepancy,
    generate_remediation_suggestions,
    prioritize_discrepancies,
    AttributionResult,
    RemediationType,
)
from src.shared.types import TestItem, Discrepancy, DiscrepancyType, SystemType, ImpactLevel


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def freq_high_impact_high_items():
    """GLU 出现 6 次（高频），ALT 出现 1 次（低频）"""
    items = [
        TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
    ] * 6
    items.append(TestItem(name="ALT", normalized_name="ALT", ner_confidence=1.0))
    return items


@pytest.fixture
def discrepancy_matrix(freq_high_impact_high_items):
    """差异矩阵：
    - GLU: HIS+LIS+EMR 三系统影响 → 基础 MEDIUM，升级 HIGH；频率 6 → 最终 HIGH
    - ALT: 仅 LIS 影响 → 基础 LOW，频率 1 → 最终 LOW
    """
    return [
        Discrepancy(
            item_name="GLU",
            affected_systems=[SystemType.HIS, SystemType.LIS, SystemType.EMR],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.MEDIUM,
        ),
        Discrepancy(
            item_name="ALT",
            affected_systems=[SystemType.LIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.LOW,
        ),
    ]


# ---------------------------------------------------------------------------
# 1. 影响分级正确性：高频高影响 = HIGH
# ---------------------------------------------------------------------------

def test_high_freq_high_impact_assessment(freq_high_impact_high_items, discrepancy_matrix):
    """高频(6次) + HIGH影响 → 最终 HIGH"""
    assessments = grade(freq_high_impact_high_items, discrepancy_matrix)

    glu_assessment = next(
        (a for a in assessments if a["discrepancy"].item_name == "GLU"), None
    )
    assert glu_assessment is not None
    assert glu_assessment["impact"] == ImpactLevel.HIGH


def test_low_freq_low_impact_assessment(freq_high_impact_high_items, discrepancy_matrix):
    """低频(1次) + LOW影响 → 最终 LOW"""
    assessments = grade(freq_high_impact_high_items, discrepancy_matrix)

    alt_assessment = next(
        (a for a in assessments if a["discrepancy"].item_name == "ALT"), None
    )
    assert alt_assessment is not None
    assert alt_assessment["impact"] == ImpactLevel.LOW


def test_summary_counts(freq_high_impact_high_items, discrepancy_matrix):
    """摘要统计正确"""
    assessments = grade(freq_high_impact_high_items, discrepancy_matrix)
    summary = get_summary(assessments)

    assert summary["high"] == 1
    assert summary["low"] == 1
    assert summary["medium"] == 0


# ---------------------------------------------------------------------------
# 2. 边界：所有项目均匹配（无差异）时 grader 输出为空列表
# ---------------------------------------------------------------------------

def test_no_discrepancies_returns_empty_list(freq_high_impact_high_items):
    """无差异矩阵 → grade 返回空列表"""
    assessments = grade(freq_high_impact_high_items, [])
    assert assessments == []


def test_empty_items_with_discrepancies():
    """空项目列表 + 有差异 → 频率为0（low band），low+low=LOW"""
    discrepancies = [
        Discrepancy(
            item_name="游离甲状腺素",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.HIGH,
        ),
    ]
    assessments = grade([], discrepancies)
    # 无频率信息 freq=0 → low band；combine_impact("low", HIGH) → LOW
    assert len(assessments) == 1
    assert assessments[0]["impact"] == ImpactLevel.LOW


# ---------------------------------------------------------------------------
# 3. 归因引擎：单系统缺失 vs 多系统缺失
# ---------------------------------------------------------------------------

def test_single_system_missing_attribution():
    """单系统缺失 → MASTER_DATA_GOVERNANCE"""
    disc = Discrepancy(
        item_name="空腹血糖",
        affected_systems=[SystemType.HIS],
        discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
        clinical_impact=ImpactLevel.HIGH,
    )
    result = attribute_discrepancy(disc, frequency=5)

    assert result.attribution_type == AttributionResult.SYSTEM_A_ONLY
    assert result.remediation == RemediationType.MASTER_DATA_GOVERNANCE
    assert result.source_system == "HIS"
    assert "仅在HIS系统" in result.reasoning


def test_multi_system_missing_attribution():
    """多系统缺失（LIS + EMR）→ BOTH_SYSTEMS"""
    disc = Discrepancy(
        item_name="糖化血红蛋白",
        affected_systems=[SystemType.LIS, SystemType.EMR],
        discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
        clinical_impact=ImpactLevel.MEDIUM,
    )
    result = attribute_discrepancy(disc, frequency=2)

    assert result.attribution_type == AttributionResult.BOTH_SYSTEMS
    assert result.remediation == RemediationType.MASTER_DATA_GOVERNANCE


def test_both_systems_code_mismatch():
    """两个系统都有编码但值不一致 → AI_SIDE_ADAPTATION"""
    disc = Discrepancy(
        item_name="肌酐",
        affected_systems=[SystemType.HIS, SystemType.LIS],
        discrepancy_type=DiscrepancyType.CODE_MISMATCH,
        clinical_impact=ImpactLevel.HIGH,
    )
    result = attribute_discrepancy(disc, frequency=3)

    assert result.attribution_type == AttributionResult.BOTH_SYSTEMS
    assert result.remediation == RemediationType.AI_SIDE_ADAPTATION
    assert "AI厂商" in result.reasoning


def test_unit_mismatch_attribution():
    """单位不一致 → AI侧适配"""
    disc = Discrepancy(
        item_name="总胆固醇",
        affected_systems=[SystemType.HIS, SystemType.LIS, SystemType.EMR],
        discrepancy_type=DiscrepancyType.UNIT_MISMATCH,
        clinical_impact=ImpactLevel.LOW,
    )
    result = attribute_discrepancy(disc, frequency=1)

    assert result.remediation == RemediationType.AI_SIDE_ADAPTATION


def test_alias_conflict_attribution():
    """别名冲突 → BOTH（主数据治理 + AI侧适配）"""
    disc = Discrepancy(
        item_name="丙氨酸氨基转移酶",
        affected_systems=[SystemType.HIS, SystemType.INSURANCE],
        discrepancy_type=DiscrepancyType.ALIAS_CONFLICT,
        clinical_impact=ImpactLevel.MEDIUM,
    )
    result = attribute_discrepancy(disc, frequency=1)

    assert result.remediation == RemediationType.BOTH


# ---------------------------------------------------------------------------
# 4. 修复建议生成合理性
# ---------------------------------------------------------------------------

def test_master_data_governance_suggestion():
    """缺失类差异 → 主数据治理建议，含信息科操作说明"""
    disc = Discrepancy(
        item_name="尿素氮",
        affected_systems=[SystemType.HIS],
        discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
        clinical_impact=ImpactLevel.MEDIUM,
    )
    suggestions = generate_remediation_suggestions([disc], {"尿素氮": 3})

    assert len(suggestions) == 1
    assert suggestions[0].remediation_type == RemediationType.MASTER_DATA_GOVERNANCE
    assert "信息科" in suggestions[0].action
    assert "尿素氮" in suggestions[0].action


def test_ai_side_adaptation_suggestion():
    """编码不一致 → AI侧适配建议，含厂商联系说明"""
    disc = Discrepancy(
        item_name="肌酐",
        affected_systems=[SystemType.HIS, SystemType.LIS],
        discrepancy_type=DiscrepancyType.CODE_MISMATCH,
        clinical_impact=ImpactLevel.HIGH,
    )
    suggestions = generate_remediation_suggestions([disc], {"肌酐": 5})

    assert len(suggestions) == 1
    assert suggestions[0].remediation_type == RemediationType.AI_SIDE_ADAPTATION
    assert "AI" in suggestions[0].action or "厂商" in suggestions[0].action


def test_priority_high_impact_high_frequency_first():
    """高影响×高频 → 优先级最高（priority 数字最小）"""
    discs = [
        Discrepancy(
            item_name="低频项",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.LOW,
        ),
        Discrepancy(
            item_name="高频高影响项",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.HIGH,
        ),
    ]
    frequencies = {"低频项": 1, "高频高影响项": 10}
    suggestions = generate_remediation_suggestions(discs, frequencies)

    assert suggestions[0].item_name == "高频高影响项"
    assert suggestions[1].item_name == "低频项"


def test_prioritize_discrepancies_sorting():
    """prioritize_discrepancies 按 (影响级别, -频率) 排序"""
    discs = [
        Discrepancy(
            item_name="低频低影响",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.LOW,
        ),
        Discrepancy(
            item_name="高频高影响",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.HIGH,
        ),
        Discrepancy(
            item_name="高频中影响",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.MEDIUM,
        ),
    ]
    frequencies = {"低频低影响": 1, "高频高影响": 10, "高频中影响": 8}
    prioritized = prioritize_discrepancies(discs, frequencies)

    assert prioritized[0].item_name == "高频高影响"
    assert prioritized[1].item_name == "高频中影响"
    assert prioritized[2].item_name == "低频低影响"