"""归因引擎：将差异归因到具体系统/字典版本，给出修复路径建议"""
from enum import Enum
from typing import Optional
from dataclasses import dataclass
from src.shared.types import Discrepancy, ImpactLevel, DiscrepancyType, SystemType


class RemediationType(Enum):
    """修复建议类型"""
    MASTER_DATA_GOVERNANCE = "master_data_governance"  # 主数据治理：补充编码映射
    AI_SIDE_ADAPTATION = "ai_side_adaptation"  # AI侧适配：要求AI厂商修正假设
    BOTH = "both"  # 两者都需要
    PENDING = "pending"  # 待定，需人工判断


class AttributionResult(Enum):
    """归因结果"""
    SYSTEM_A_ONLY = "system_a_only"  # 仅A系统有编码
    SYSTEM_B_ONLY = "system_b_only"  # 仅B系统有编码
    BOTH_SYSTEMS = "both_systems"  # 两个系统都有编码（但值不一致）
    NEITHER_SYSTEM = "neither_system"  # 两个系统都无编码


@dataclass
class Attribution:
    """归因结果"""
    source_system: Optional[str] = None  # 引入差异的系统
    attribution_type: AttributionResult = AttributionResult.NEITHER_SYSTEM
    remediation: RemediationType = RemediationType.PENDING
    reasoning: str = ""
    priority: int = 0  # 优先级，数字越小优先级越高


@dataclass
class RemediationSuggestion:
    """修复建议"""
    item_name: str
    remediation_type: RemediationType
    action: str
    priority: int
    impact: ImpactLevel
    reasoning: str


def _get_system_name(system: SystemType) -> str:
    """获取系统名称"""
    return system.name


def attribute_discrepancy(discrepancy: Discrepancy, frequency: int = 1) -> Attribution:
    """分析单个差异项的归因

    Args:
        discrepancy: 差异项
        frequency: 该项目在AI报告中出现的频率

    Returns:
        Attribution 归因结果
    """
    systems = discrepancy.affected_systems
    discrepancy_type = discrepancy.discrepancy_type

    # 判断归因类型
    if len(systems) == 1:
        # 只有一个系统有编码
        system = systems[0]
        source_system = _get_system_name(system)
        attribution_type = AttributionResult.SYSTEM_A_ONLY
    else:
        # 多个系统有编码但不一致
        attribution_type = AttributionResult.BOTH_SYSTEMS
        source_system = "|".join(_get_system_name(s) for s in systems)

    # 判断修复建议类型
    if discrepancy_type == DiscrepancyType.MISSING_IN_SYSTEM:
        # 编码缺失 → 主数据治理
        remediation = RemediationType.MASTER_DATA_GOVERNANCE
    elif discrepancy_type == DiscrepancyType.CODE_MISMATCH:
        # 编码不一致 → AI侧适配
        remediation = RemediationType.AI_SIDE_ADAPTATION
    elif discrepancy_type == DiscrepancyType.UNIT_MISMATCH:
        # 单位不一致 → AI侧适配
        remediation = RemediationType.AI_SIDE_ADAPTATION
    elif discrepancy_type == DiscrepancyType.ALIAS_CONFLICT:
        # 别名冲突 → 两者都需要
        remediation = RemediationType.BOTH
    elif discrepancy_type == DiscrepancyType.SEMANTIC_DIFF:
        # 语义差异 → 主数据治理
        remediation = RemediationType.MASTER_DATA_GOVERNANCE
    else:
        remediation = RemediationType.PENDING

    # 计算优先级：impact_order越小频率越高 → 优先级数字越小（越高）
    # impact_order: high=0, medium=1, low=2（数字小=高优先级）
    impact_order = {"high": 0, "medium": 1, "low": 2}
    order = impact_order.get(discrepancy.clinical_impact.value, 1)
    priority = order * 100 - frequency

    # 生成推理说明
    reasoning = _generate_reasoning(attribution_type, remediation, source_system, discrepancy)

    return Attribution(
        source_system=source_system,
        attribution_type=attribution_type,
        remediation=remediation,
        reasoning=reasoning,
        priority=priority
    )


def _generate_reasoning(
    attribution_type: AttributionResult,
    remediation: RemediationType,
    source_system: Optional[str],
    discrepancy: Discrepancy
) -> str:
    """生成归因推理说明"""
    parts = []

    if attribution_type == AttributionResult.SYSTEM_A_ONLY:
        parts.append(f"项目仅在{source_system}系统有编码记录，判定为{source_system}字典版本缺失")
    elif attribution_type == AttributionResult.BOTH_SYSTEMS:
        parts.append("项目在多个系统中存在编码，但编码值不一致")
    elif attribution_type == AttributionResult.NEITHER_SYSTEM:
        parts.append("项目在任何系统中均无编码记录")

    if remediation == RemediationType.MASTER_DATA_GOVERNANCE:
        parts.append("建议通过主数据治理补充编码映射解决")
    elif remediation == RemediationType.AI_SIDE_ADAPTATION:
        parts.append("建议联系AI厂商修正其对检验项目的编码假设")
    elif remediation == RemediationType.BOTH:
        parts.append("建议同时进行主数据治理和AI侧适配")
    else:
        parts.append("需人工进一步判断")

    return "; ".join(parts)


def generate_remediation_suggestions(
    discrepancies: list[Discrepancy],
    frequencies: dict[str, int]
) -> list[RemediationSuggestion]:
    """生成修复建议列表

    Args:
        discrepancies: 差异项列表
        frequencies: 各检验项目在AI报告中的出现频率

    Returns:
        按优先级排序的修复建议列表
    """
    suggestions = []

    for disc in discrepancies:
        attribution = attribute_discrepancy(
            discrepancy=disc,
            frequency=frequencies.get(disc.item_name, 1)
        )

        # 生成具体操作建议
        action = _generate_action(attribution, disc)

        suggestion = RemediationSuggestion(
            item_name=disc.item_name,
            remediation_type=attribution.remediation,
            action=action,
            priority=attribution.priority,
            impact=disc.clinical_impact,
            reasoning=attribution.reasoning
        )
        suggestions.append(suggestion)

    # 按优先级排序（数字越小优先级越高）
    suggestions.sort(key=lambda s: s.priority)

    return suggestions


def _generate_action(attribution: Attribution, discrepancy: Discrepancy) -> str:
    """生成具体修复操作建议"""
    if attribution.remediation == RemediationType.MASTER_DATA_GOVERNANCE:
        if attribution.source_system:
            return f"请信息科在{attribution.source_system}字典中补充'{discrepancy.item_name}'的编码映射记录"
        return f"请信息科在相关系统字典中补充'{discrepancy.item_name}'的编码映射记录"
    elif attribution.remediation == RemediationType.AI_SIDE_ADAPTATION:
        return f"请联系AI产品厂商，修正AI对'{discrepancy.item_name}'的编码假设，与{attribution.source_system}系统保持一致"
    elif attribution.remediation == RemediationType.BOTH:
        return "请信息科先完成主数据治理，再联系AI厂商适配"
    else:
        return f"需人工评估'{discrepancy.item_name}'的差异情况后决定处理方式"


def prioritize_discrepancies(
    discrepancies: list[Discrepancy],
    frequencies: dict[str, int]
) -> list[Discrepancy]:
    """按临床影响级别和出现频率综合排序差异项

    Args:
        discrepancies: 差异项列表
        frequencies: 各检验项目在AI报告中的出现频率

    Returns:
        排序后的差异项列表
    """
    impact_order = {"high": 0, "medium": 1, "low": 2}

    def sort_key(disc: Discrepancy) -> tuple:
        impact_score = impact_order.get(disc.clinical_impact.value, 1)
        freq = frequencies.get(disc.item_name, 0)
        return (impact_score, -freq)

    return sorted(discrepancies, key=sort_key)