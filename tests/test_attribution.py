"""归因引擎测试"""
import pytest
from src.grader.attribution import (
    attribute_discrepancy,
    AttributionResult,
    RemediationType,
    generate_remediation_suggestions,
    prioritize_discrepancies,
)
from src.shared.types import Discrepancy, ImpactLevel, DiscrepancyType, SystemType


class TestAttributeDiscrepancy:
    """测试差异归因"""

    def test_single_system_missing(self):
        """单系统缺失：HIS有编码，其他系统无"""
        disc = Discrepancy(
            item_name="空腹血糖",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.HIGH,
        )
        result = attribute_discrepancy(disc, frequency=5)

        assert result.source_system == "HIS"
        assert result.attribution_type == AttributionResult.SYSTEM_A_ONLY
        assert result.remediation == RemediationType.MASTER_DATA_GOVERNANCE
        assert "仅在HIS系统" in result.reasoning

    def test_multiple_systems_missing(self):
        """多系统缺失：LIS和EMR都无编码"""
        disc = Discrepancy(
            item_name="糖化血红蛋白",
            affected_systems=[SystemType.LIS, SystemType.EMR],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        result = attribute_discrepancy(disc, frequency=2)

        assert result.remediation == RemediationType.AI_SIDE_ADAPTATION
        assert result.priority >= 1

    def test_code_mismatch_leads_to_ai_adaptation(self):
        """编码不一致 → AI侧适配"""
        disc = Discrepancy(
            item_name="肌酐",
            affected_systems=[SystemType.HIS, SystemType.LIS],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.HIGH,
        )
        result = attribute_discrepancy(disc, frequency=3)

        assert result.remediation == RemediationType.AI_SIDE_ADAPTATION
        assert "AI厂商" in result.reasoning

    def test_alias_conflict_leads_to_both(self):
        """别名冲突 → 两者都需要"""
        disc = Discrepancy(
            item_name="丙氨酸氨基转移酶",
            affected_systems=[SystemType.HIS, SystemType.INSURANCE],
            discrepancy_type=DiscrepancyType.ALIAS_CONFLICT,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        result = attribute_discrepancy(disc, frequency=1)

        assert result.remediation == RemediationType.BOTH

    def test_unit_mismatch_leads_to_ai_adaptation(self):
        """单位不一致 → AI侧适配"""
        disc = Discrepancy(
            item_name="总胆固醇",
            affected_systems=[SystemType.HIS, SystemType.LIS, SystemType.EMR],
            discrepancy_type=DiscrepancyType.UNIT_MISMATCH,
            clinical_impact=ImpactLevel.LOW,
        )
        result = attribute_discrepancy(disc, frequency=1)

        assert result.remediation == RemediationType.AI_SIDE_ADAPTATION

    def test_priority_calculation(self):
        """优先级计算：高影响×高频=高优先级（数字小）"""
        disc_high = Discrepancy(
            item_name="血糖",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.HIGH,
        )
        result_high = attribute_discrepancy(disc_high, frequency=10)
        result_low = attribute_discrepancy(disc_high, frequency=1)

        assert result_high.priority < result_low.priority


class TestGenerateRemediationSuggestions:
    """测试修复建议生成"""

    def test_single_discrepancy(self):
        """单个差异项生成建议"""
        disc = Discrepancy(
            item_name="尿素氮",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        suggestions = generate_remediation_suggestions([disc], {"尿素氮": 3})

        assert len(suggestions) == 1
        assert suggestions[0].item_name == "尿素氮"
        assert suggestions[0].remediation_type == RemediationType.MASTER_DATA_GOVERNANCE
        assert "信息科" in suggestions[0].action

    def test_multiple_discrepancies_sorted(self):
        """多个差异项按优先级排序"""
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
        suggestions = generate_remediation_suggestions(
            discs, {"低频项": 1, "高频高影响项": 10}
        )

        assert suggestions[0].item_name == "高频高影响项"
        assert suggestions[1].item_name == "低频项"


class TestPrioritizeDiscrepancies:
    """测试差异项排序"""

    def test_high_impact_first(self):
        """高影响项排在前面"""
        discs = [
            Discrepancy(
                item_name="低影响项",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.LOW,
            ),
            Discrepancy(
                item_name="高影响项",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.HIGH,
            ),
        ]
        prioritized = prioritize_discrepancies(discs, {"低影响项": 1, "高影响项": 1})

        assert prioritized[0].item_name == "高影响项"
        assert prioritized[1].item_name == "低影响项"

    def test_same_impact_high_frequency_first(self):
        """相同影响级别时，高频项排前面"""
        discs = [
            Discrepancy(
                item_name="低频项",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.HIGH,
            ),
            Discrepancy(
                item_name="高频项",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.HIGH,
            ),
        ]
        prioritized = prioritize_discrepancies(discs, {"低频项": 1, "高频项": 20})

        assert prioritized[0].item_name == "高频项"
        assert prioritized[1].item_name == "低频项"