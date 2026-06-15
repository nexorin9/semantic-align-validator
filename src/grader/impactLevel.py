"""按临床影响范围分级（global：影响全系统诊断 vs local：仅影响某类诊断）"""
from typing import TypedDict

from src.shared.types import Discrepancy, SystemType, ImpactLevel


class ImpactAssessment(TypedDict):
    """影响评估结果"""
    discrepancy: Discrepancy
    impact: ImpactLevel


def assess_impact(discrepancy: Discrepancy) -> ImpactLevel:
    """评估单个差异项的临床影响级别

    判断逻辑：
    - global: 影响 ≥3 个系统，或涉及 INSURANCE（医保结算强相关）
    - local:  仅影响 1 个系统
    - medium: 其他情况（2 个系统，或 1 个系统但高频率）
    """
    affected_count = len(discrepancy.affected_systems)
    has_insurance = SystemType.INSURANCE in discrepancy.affected_systems

    if affected_count >= 3:
        return ImpactLevel.HIGH
    if affected_count == 1:
        return ImpactLevel.LOW
    # 2 个系统，或有 insurance 参与
    if affected_count == 2 or has_insurance:
        return ImpactLevel.MEDIUM

    return ImpactLevel.MEDIUM


def grade_discrepancies(discrepancies: list[Discrepancy]) -> list[ImpactAssessment]:
    """对差异列表批量评级"""
    return [ImpactAssessment(discrepancy=d, impact=assess_impact(d)) for d in discrepancies]
