"""统计每个检验项目在 AI 报告中的出现频率（高频/中频/低频）"""
from collections import Counter
from typing import TypedDict

from src.shared.types import TestItem


class FrequencyBand(TypedDict):
    """频率分段
    - count: 出现次数
    - band: high/medium/low
    """
    item_name: str
    count: int
    band: str  # "high" | "medium" | "low"


# 频率阈值（可配置）
HIGH_THRESHOLD = 5
MEDIUM_THRESHOLD = 2


def calculate_frequency(test_items: list[TestItem]) -> list[FrequencyBand]:
    """统计每个检验项目在 AI 报告中出现的频率

    Args:
        test_items: 从AI报告中提取的检验项目列表

    Returns:
        按频率分段的列表，含 item_name/count/band
    """
    if not test_items:
        return []

    # 按标准化名称归并计数（同一项目的不同写法归一后算在一起）
    name_counter: Counter[str] = Counter()
    for item in test_items:
        name_counter[item.normalized_name] += 1

    result: list[FrequencyBand] = []
    for name, count in name_counter.items():
        if count >= HIGH_THRESHOLD:
            band = "high"
        elif count >= MEDIUM_THRESHOLD:
            band = "medium"
        else:
            band = "low"
        result.append(FrequencyBand(item_name=name, count=count, band=band))

    return result


def get_frequency_dict(test_items: list[TestItem]) -> dict[str, int]:
    """返回 {normalized_name: count } 字典，便于 grader 组合使用"""
    if not test_items:
        return {}
    counter: Counter[str] = Counter(item.normalized_name for item in test_items)
    return dict(counter)
