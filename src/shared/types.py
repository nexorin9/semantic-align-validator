from enum import Enum
from typing import Optional
from dataclasses import dataclass, field
from datetime import datetime


class ImpactLevel(Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


class DiscrepancyType(Enum):
    MISSING_IN_SYSTEM = "missing_in_system"
    CODE_MISMATCH = "code_mismatch"
    ALIAS_CONFLICT = "alias_conflict"
    UNIT_MISMATCH = "unit_mismatch"
    SEMANTIC_DIFF = "semantic_diff"


class SystemType(Enum):
    HIS = "his"
    LIS = "lis"
    EMR = "emr"
    INSURANCE = "insurance"


@dataclass
class TestItem:
    name: str
    normalized_name: str
    ner_confidence: float
    source_text: Optional[str] = None
    aliases: list[str] = field(default_factory=list)


@dataclass
class Discrepancy:
    item_name: str
    affected_systems: list[SystemType]
    discrepancy_type: DiscrepancyType
    clinical_impact: ImpactLevel
    attribution: str = ""
    remediation: str = ""
    matched_codes: dict[str, str] = field(default_factory=dict)


@dataclass
class ValidationRun:
    run_id: str
    ai_product_name: str
    ai_version: str
    dict_version: str
    status: str
    timestamp: datetime = field(default_factory=datetime.now)
    test_items: list[TestItem] = field(default_factory=list)
    discrepancies: list[Discrepancy] = field(default_factory=list)


@dataclass
class DiffMatrix:
    matched_items: list[dict] = field(default_factory=list)
    unmatched_items: list[dict] = field(default_factory=list)
    cross_system_discrepancies: list[Discrepancy] = field(default_factory=list)
