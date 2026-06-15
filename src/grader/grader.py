"""impactGrader 主入口：整合频率计算 + 影响分级"""
from src.grader.frequencyCalc import get_frequency_dict
from src.grader.impactLevel import grade_discrepancies, ImpactAssessment
from src.shared.types import Discrepancy, TestItem, ImpactLevel
from src.shared.audit import AuditOperation, get_logger


# 频率 × 影响组合矩阵
# 频率高 + 影响高 → HIGH
# 频率低 + 影响低 → LOW
# 其余 → 由 impactLevel 决定
def combine_impact(freq_band: str, base_impact: ImpactLevel) -> ImpactLevel:
    """将频率带与基础影响级别组合为最终级别"""
    if freq_band == "high" and base_impact == ImpactLevel.HIGH:
        return ImpactLevel.HIGH
    if freq_band == "low" and base_impact == ImpactLevel.LOW:
        return ImpactLevel.LOW
    return base_impact


def grade(
    test_items: list[TestItem],
    discrepancies: list[Discrepancy],
    run_id: str = "",
    ai_product_name: str = "",
    ai_version: str = "",
    dict_version: str = "",
    operator: str = "system",
) -> list[ImpactAssessment]:
    """完整分级流水线

    1. 计算每个检验项目的出现频率
    2. 对每个差异项评估临床影响范围（基础级别）
    3. 将频率带与基础级别组合为最终 ImpactLevel
    """
    logger = get_logger(operator=operator)
    logger.log(
        AuditOperation.GRADE_START,
        run_id=run_id,
        ai_product_name=ai_product_name,
        ai_version=ai_version,
        dict_version=dict_version,
        detail=f"开始影响分级，项目数: {len(discrepancies)}",
    )

    try:
        if not discrepancies:
            logger.log(
                AuditOperation.GRADE_COMPLETE,
                run_id=run_id,
                ai_product_name=ai_product_name,
                ai_version=ai_version,
                dict_version=dict_version,
                detail="无差异项，分级结果为空",
            )
            return []

        # 频率统计
        freq_dict = get_frequency_dict(test_items)

        # 影响分级
        assessments = grade_discrepancies(discrepancies)

        # 组合频率 + 影响
        result: list[ImpactAssessment] = []
        for a in assessments:
            item_name = a["discrepancy"].item_name
            freq_count = freq_dict.get(item_name, 0)

            # 确定频率带
            if freq_count >= 5:
                freq_band = "high"
            elif freq_count >= 2:
                freq_band = "medium"
            else:
                freq_band = "low"

            final_impact = combine_impact(freq_band, a["impact"])
            result.append(ImpactAssessment(discrepancy=a["discrepancy"], impact=final_impact))

        high = sum(1 for a in result if a["impact"] == ImpactLevel.HIGH)
        medium = sum(1 for a in result if a["impact"] == ImpactLevel.MEDIUM)
        low = sum(1 for a in result if a["impact"] == ImpactLevel.LOW)
        logger.log(
            AuditOperation.GRADE_COMPLETE,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"分级完成，高影响 {high}，中影响 {medium}，低影响 {low}",
        )
        return result

    except Exception as e:
        logger.log(
            AuditOperation.GRADE_FAIL,
            run_id=run_id,
            ai_product_name=ai_product_name,
            ai_version=ai_version,
            dict_version=dict_version,
            detail=f"分级失败: {e}",
            status="FAIL",
        )
        raise


def get_summary(assessments: list[ImpactAssessment]) -> dict:
    """生成评估摘要：各影响级别数量"""
    counts = {"high": 0, "medium": 0, "low": 0, "unknown": 0}
    for a in assessments:
        counts[a["impact"].value] += 1
    return counts