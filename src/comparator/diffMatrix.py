"""差异矩阵数据结构：matched_items / unmatched_items / cross_system_discrepancies。"""
from __future__ import annotations

from dataclasses import dataclass, field

from .csv_reader import DictEntry


@dataclass
class MatchedItem:
    """已匹配条目。"""
    query_name: str           # AI 报告中引用的检验项目名称
    dict_entry: DictEntry      # 命中的字典条目
    similarity: float         # 相似度
    match_type: str           # exact | fuzzy | alias


@dataclass
class CrossSystemDiscrepancy:
    """
    跨系统编码差异：同一项目在多个系统有编码，但值不同。
    例如：HIS 有编码，LIS 无编码 → 该项目在 LIS 侧缺失
    """
    item_name: str
    system: str                        # 差异所在系统（his/lis/emr/insurance）
    discrepancy_type: str              # missing | mismatch
    detail: str                        # 差异说明


@dataclass
class DiffMatrix:
    """差异矩阵。"""
    matched_items: list[MatchedItem] = field(default_factory=list)
    unmatched_items: list[str] = field(default_factory=list)   # AI 报告中有但字典中无匹配
    cross_system_discrepancies: list[CrossSystemDiscrepancy] = field(default_factory=list)
    ambiguous_items: list[AmbiguousMatch] = field(default_factory=list)  # 一对多歧义匹配

    @property
    def total_discrepancies(self) -> int:
        return len(self.unmatched_items) + len(self.cross_system_discrepancies)


@dataclass
class AmbiguousMatch:
    """一对多歧义匹配：AI 引用的项目名称可匹配多个字典条目。"""
    query_name: str                      # AI 报告中的检验项目名称
    candidates: list[tuple[str, float]]  # (字典条目名, 相似度) 列表，按相似度降序
    suggested: str                        # 推荐的唯一匹配（相似度最高的）