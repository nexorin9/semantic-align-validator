"""测试 shared/types.py 类型定义"""
import pytest
from datetime import datetime
from src.shared.types import (
    ImpactLevel,
    DiscrepancyType,
    SystemType,
    TestItem,
    Discrepancy,
    ValidationRun,
    DiffMatrix,
)


class TestImpactLevel:
    def test_enum_values(self):
        assert ImpactLevel.HIGH.value == "high"
        assert ImpactLevel.MEDIUM.value == "medium"
        assert ImpactLevel.LOW.value == "low"
        assert ImpactLevel.UNKNOWN.value == "unknown"

    def test_enum_count(self):
        assert len(ImpactLevel) == 4


class TestDiscrepancyType:
    def test_enum_values(self):
        assert DiscrepancyType.MISSING_IN_SYSTEM.value == "missing_in_system"
        assert DiscrepancyType.CODE_MISMATCH.value == "code_mismatch"
        assert DiscrepancyType.ALIAS_CONFLICT.value == "alias_conflict"
        assert DiscrepancyType.UNIT_MISMATCH.value == "unit_mismatch"
        assert DiscrepancyType.SEMANTIC_DIFF.value == "semantic_diff"

    def test_enum_count(self):
        assert len(DiscrepancyType) == 5


class TestSystemType:
    def test_enum_values(self):
        assert SystemType.HIS.value == "his"
        assert SystemType.LIS.value == "lis"
        assert SystemType.EMR.value == "emr"
        assert SystemType.INSURANCE.value == "insurance"

    def test_enum_count(self):
        assert len(SystemType) == 4


class TestTestItem:
    def test_creation(self):
        item = TestItem(
            name="空腹血糖",
            normalized_name="GLU_FASTING",
            ner_confidence=0.9,
            source_text="空腹血糖(GLU)",
            aliases=["GLU-Fasting", "血糖（空腹）"],
        )
        assert item.name == "空腹血糖"
        assert item.normalized_name == "GLU_FASTING"
        assert item.ner_confidence == 0.9
        assert item.source_text == "空腹血糖(GLU)"
        assert item.aliases == ["GLU-Fasting", "血糖（空腹）"]

    def test_default_aliases(self):
        item = TestItem(name="血糖", normalized_name="GLU", ner_confidence=1.0)
        assert item.aliases == []

    def test_immutability(self):
        item = TestItem(name="血糖", normalized_name="GLU", ner_confidence=1.0)
        with pytest.raises(AttributeError):
            item.name = "新血糖"


class TestDiscrepancy:
    def test_creation(self):
        disc = Discrepancy(
            item_name="空腹血糖",
            affected_systems=[SystemType.HIS, SystemType.LIS],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.HIGH,
            attribution="HIS系统编码缺失",
            remediation="主数据治理",
            matched_codes={SystemType.HIS: "GLU001", SystemType.LIS: "GLU002"},
        )
        assert disc.item_name == "空腹血糖"
        assert disc.affected_systems == [SystemType.HIS, SystemType.LIS]
        assert disc.discrepancy_type == DiscrepancyType.CODE_MISMATCH
        assert disc.clinical_impact == ImpactLevel.HIGH
        assert disc.attribution == "HIS系统编码缺失"
        assert disc.remediation == "主数据治理"
        assert disc.matched_codes == {SystemType.HIS: "GLU001", SystemType.LIS: "GLU002"}

    def test_default_attribution(self):
        disc = Discrepancy(
            item_name="空腹血糖",
            affected_systems=[SystemType.HIS],
            discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
            clinical_impact=ImpactLevel.MEDIUM,
        )
        assert disc.attribution == ""
        assert disc.remediation == ""


class TestValidationRun:
    def test_creation(self):
        run = ValidationRun(
            run_id="run_001",
            ai_product_name="AI诊断系统",
            ai_version="1.0.0",
            dict_version="v20240101",
            status="completed",
            test_items=[
                TestItem(name="空腹血糖", normalized_name="GLU", ner_confidence=0.9)
            ],
            discrepancies=[
                Discrepancy(
                    item_name="空腹血糖",
                    affected_systems=[SystemType.HIS],
                    discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                    clinical_impact=ImpactLevel.MEDIUM,
                )
            ],
        )
        assert run.run_id == "run_001"
        assert run.ai_product_name == "AI诊断系统"
        assert run.ai_version == "1.0.0"
        assert run.dict_version == "v20240101"
        assert run.status == "completed"
        assert len(run.test_items) == 1
        assert len(run.discrepancies) == 1

    def test_default_timestamp(self):
        run = ValidationRun(
            run_id="run_002",
            ai_product_name="AI诊断系统",
            ai_version="1.0.0",
            dict_version="v20240101",
            status="pending",
        )
        assert isinstance(run.timestamp, datetime)

    def test_default_empty_lists(self):
        run = ValidationRun(
            run_id="run_003",
            ai_product_name="AI诊断系统",
            ai_version="1.0.0",
            dict_version="v20240101",
            status="pending",
        )
        assert run.test_items == []
        assert run.discrepancies == []


class TestDiffMatrix:
    def test_creation(self):
        dm = DiffMatrix(
            matched_items=[{"name": "空腹血糖", "code": "GLU001"}],
            unmatched_items=[{"name": "糖化血红蛋白", "code": None}],
            cross_system_discrepancies=[
                Discrepancy(
                    item_name="空腹血糖",
                    affected_systems=[SystemType.HIS, SystemType.LIS],
                    discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                    clinical_impact=ImpactLevel.HIGH,
                )
            ],
        )
        assert len(dm.matched_items) == 1
        assert len(dm.unmatched_items) == 1
        assert len(dm.cross_system_discrepancies) == 1

    def test_default_empty(self):
        dm = DiffMatrix()
        assert dm.matched_items == []
        assert dm.unmatched_items == []
        assert dm.cross_system_discrepancies == []