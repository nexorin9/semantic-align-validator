"""JSON 差异报告生成器"""
import json
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from src.shared.types import ValidationRun, Discrepancy, ImpactLevel
from src.grader.attribution import attribute_discrepancy
from src.shared.audit import AuditOperation, get_logger


class JSONReportEncoder(json.JSONEncoder):
    """自定义 JSON 编码器，支持日期和枚举序列化"""

    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, Enum):
            return obj.value
        return super().default(obj)


def generate_json_report(
    validation_run: ValidationRun,
    frequencies: Optional[dict[str, int]] = None,
    operator: str = "system"
) -> str:
    """生成结构化 JSON 差异报告

    Args:
        validation_run: 验证运行记录
        frequencies: 各检验项目在AI报告中的出现频率
        operator: 操作者标识

    Returns:
        JSON 格式差异报告字符串
    """
    if frequencies is None:
        frequencies = {}

    # 生成报告运行 ID（如果 ValidationRun 没有提供）
    report_run_id = validation_run.run_id or f"rpt_{uuid.uuid4().hex[:12]}"

    # 统计摘要
    total_discrepancies = len(validation_run.discrepancies)
    high_impact = sum(1 for d in validation_run.discrepancies if d.clinical_impact == ImpactLevel.HIGH)
    medium_impact = sum(1 for d in validation_run.discrepancies if d.clinical_impact == ImpactLevel.MEDIUM)
    low_impact = sum(1 for d in validation_run.discrepancies if d.clinical_impact == ImpactLevel.LOW)

    # 按影响级别和频率排序差异项
    sorted_discrepancies = _sort_discrepancies(validation_run.discrepancies, frequencies)

    # 构建差异项列表
    discrepancy_list = []
    for disc in sorted_discrepancies:
        attribution = attribute_discrepancy(disc, frequencies.get(disc.item_name, 1))
        remediation = _build_remediation(disc, attribution)

        discrepancy_entry = {
            "item_name": disc.item_name,
            "affected_systems": [s.value for s in disc.affected_systems],
            "discrepancy_type": disc.discrepancy_type.value,
            "clinical_impact": disc.clinical_impact.value,
            "attribution": attribution.reasoning,
            "remediation": remediation,
            "priority": attribution.priority,
            "matched_codes": {k: v for k, v in disc.matched_codes.items()}
        }
        discrepancy_list.append(discrepancy_entry)

    # 构建报告结构
    report = {
        "report_id": f"rpt_{uuid.uuid4().hex[:12]}",
        "run_id": report_run_id,
        "timestamp": datetime.now().isoformat(),
        "validation_time": validation_run.timestamp.isoformat() if validation_run.timestamp else datetime.now().isoformat(),
        "summary": {
            "total_discrepancies": total_discrepancies,
            "high_impact": high_impact,
            "medium_impact": medium_impact,
            "low_impact": low_impact,
            "total_test_items": len(validation_run.test_items)
        },
        "audit": {
            "ai_product_name": validation_run.ai_product_name,
            "ai_version": validation_run.ai_version,
            "dict_version": validation_run.dict_version,
            "operator": operator,
            "generated_at": datetime.now().isoformat()
        },
        "discrepancies": discrepancy_list
    }

    return json.dumps(report, ensure_ascii=False, indent=2, cls=JSONReportEncoder)


def _sort_discrepancies(
    discrepancies: list[Discrepancy],
    frequencies: dict[str, int]
) -> list[Discrepancy]:
    """按临床影响级别和频率排序差异项"""
    impact_order = {"high": 0, "medium": 1, "low": 2}

    def sort_key(disc: Discrepancy) -> tuple:
        impact_score = impact_order.get(disc.clinical_impact.value, 1)
        freq = frequencies.get(disc.item_name, 0)
        return (impact_score, -freq)

    return sorted(discrepancies, key=sort_key)


def _build_remediation(discrepancy: Discrepancy, attribution) -> str:
    """构建修复建议文本"""
    from src.grader.attribution import RemediationType

    remediation_map = {
        RemediationType.MASTER_DATA_GOVERNANCE: "主数据治理",
        RemediationType.AI_SIDE_ADAPTATION: "AI侧适配",
        RemediationType.BOTH: "主数据治理+AI侧适配",
        RemediationType.PENDING: "待定"
    }

    rem_type = attribution.remediation if hasattr(attribution, 'remediation') else None
    if rem_type is None:
        return "待定"

    rem_text = remediation_map.get(rem_type, "待定")
    if attribution.source_system:
        return f"{rem_text}（建议联系{attribution.source_system}系统）"
    return rem_text


def save_json_report(
    validation_run: ValidationRun,
    output_path: str,
    frequencies: Optional[dict[str, int]] = None,
    operator: str = "system"
) -> None:
    """保存 JSON 报告到文件

    Args:
        validation_run: 验证运行记录
        output_path: 输出文件路径
        frequencies: 各检验项目频率
        operator: 操作者
    """
    logger = get_logger(operator=operator)
    logger.log(
        AuditOperation.REPORT_GENERATED,
        run_id=validation_run.run_id,
        ai_product_name=validation_run.ai_product_name,
        ai_version=validation_run.ai_version,
        dict_version=validation_run.dict_version,
        detail=f"JSON报告已生成: {output_path}",
    )
    report_json = generate_json_report(validation_run, frequencies, operator)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report_json)


