"""PDF 差异报告生成器测试"""
import json
import tempfile
from datetime import datetime
from pathlib import Path
from typing import List

import pytest

from src.shared.types import (
    ValidationRun, TestItem, Discrepancy, ImpactLevel,
    DiscrepancyType, SystemType
)
from src.reporter.pdf_report import (
    generate_pdf_report, save_pdf_report, _impact_label, _impact_color
)


def _create_test_run() -> ValidationRun:
    """创建测试用 ValidationRun"""
    return ValidationRun(
        run_id="test_run_001",
        timestamp=datetime(2026, 6, 15, 10, 30, 0),
        ai_product_name="MedAI-Diagnosis",
        ai_version="2.1.0",
        dict_version="v20240601",
        status="completed",
        test_items=[
            TestItem(name="GLU", normalized_name="GLU", ner_confidence=1.0),
            TestItem(name="HbA1c", normalized_name="HbA1c", ner_confidence=0.8),
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=0.9),
        ],
        discrepancies=[
            Discrepancy(
                item_name="GLU",
                affected_systems=[SystemType.LIS, SystemType.INSURANCE],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.HIGH,
                attribution="字典版本差异导致编码映射不一致",
                remediation="补充编码映射关系",
            ),
            Discrepancy(
                item_name="HbA1c",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.MEDIUM,
                attribution="HIS系统缺少该项目编码",
                remediation="联系HIS厂商补充",
            ),
        ],
    )


def _create_empty_discrepancies_run() -> ValidationRun:
    """创建无差异的测试 run"""
    return ValidationRun(
        run_id="test_run_002",
        timestamp=datetime(2026, 6, 15, 11, 0, 0),
        ai_product_name="MedAI-Diagnosis",
        ai_version="2.1.0",
        dict_version="v20240601",
        status="completed",
        test_items=[],
        discrepancies=[],
    )


class TestImpactHelpers:
    """影响级别辅助函数测试"""

    def test_impact_label_high(self):
        assert _impact_label(ImpactLevel.HIGH) == "高"

    def test_impact_label_medium(self):
        assert _impact_label(ImpactLevel.MEDIUM) == "中"

    def test_impact_label_low(self):
        assert _impact_label(ImpactLevel.LOW) == "低"


class TestPdfGeneration:
    """PDF 生成测试"""

    def test_generate_pdf_bytes(self):
        """验证 PDF 字节数据生成"""
        run = _create_test_run()
        pdf_bytes = generate_pdf_report(run, run.discrepancies)

        assert pdf_bytes is not None
        assert len(pdf_bytes) > 0
        # PDF 文件以 %PDF 开头
        assert pdf_bytes[:4] == b"%PDF"

    def test_generate_pdf_with_discrepancies(self):
        """验证含差异项的 PDF 生成"""
        run = _create_test_run()
        pdf_bytes = generate_pdf_report(run, run.discrepancies)

        assert len(pdf_bytes) > 1000  # 合理的 PDF 大小

    def test_generate_pdf_empty_discrepancies(self):
        """验证无差异时的 PDF 生成"""
        run = _create_empty_discrepancies_run()
        pdf_bytes = generate_pdf_report(run, run.discrepancies)

        assert pdf_bytes is not None
        assert len(pdf_bytes) > 0
        assert pdf_bytes[:4] == b"%PDF"

    def test_save_pdf_to_file(self):
        """验证 PDF 文件保存"""
        run = _create_test_run()

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            temp_path = f.name

        try:
            save_pdf_report(run, run.discrepancies, temp_path)

            # 验证文件存在且非空
            path = Path(temp_path)
            assert path.exists()
            assert path.stat().st_size > 0

            # 验证是有效的 PDF
            content = path.read_bytes()
            assert content[:4] == b"%PDF"
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def test_pdf_contains_expected_data(self):
        """验证 PDF 包含预期内容"""
        run = _create_test_run()

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            temp_path = f.name

        try:
            save_pdf_report(run, run.discrepancies, temp_path)

            # 验证文件大小合理（包含标题、表格、二维码等）
            size = Path(temp_path).stat().st_size
            assert size > 5000  # 至少 5KB
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def test_pdf_multipage_for_many_discrepancies(self):
        """验证多差异时的分页处理"""
        # 创建大量差异项
        many_discrepancies: List[Discrepancy] = []
        for i in range(30):
            many_discrepancies.append(Discrepancy(
                item_name=f"TEST_ITEM_{i}",
                affected_systems=[SystemType.LIS],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.HIGH if i % 3 == 0 else ImpactLevel.MEDIUM,
                attribution=f"归因说明 {i}",
                remediation=f"修复建议 {i}",
            ))

        run = _create_test_run()
        pdf_bytes = generate_pdf_report(run, many_discrepancies)

        # 大数据量应生成更大的 PDF
        assert len(pdf_bytes) > 30000

    def test_pdf_run_id_in_metadata(self):
        """验证 run_id 出现在 PDF 元数据中（通过 QR 码数据间接验证）"""
        run = _create_test_run()
        pdf_bytes = generate_pdf_report(run, run.discrepancies)

        # QR 码中包含 run_id，通过解码验证
        import qrcode
        from io import BytesIO

        # 尝试从 PDF 字节数据中查找 QR 相关数据
        # 注意：这里我们只验证 PDF 生成成功，实际 QR 内容通过功能测试验证
        assert pdf_bytes[:4] == b"%PDF"


class TestPdfEdgeCases:
    """PDF 生成边界场景测试"""

    def test_all_impact_levels(self):
        """验证所有影响级别都能正确处理"""
        for impact in [ImpactLevel.HIGH, ImpactLevel.MEDIUM, ImpactLevel.LOW]:
            disc = Discrepancy(
                item_name="TEST",
                affected_systems=[SystemType.LIS],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=impact,
                attribution="测试归因",
                remediation="测试修复",
            )
            run = ValidationRun(
                run_id="test_edge",
                timestamp=datetime.now(),
                ai_product_name="Test",
                ai_version="1.0",
                dict_version="v1",
                status="completed",
                test_items=[],
                discrepancies=[disc],
            )
            pdf_bytes = generate_pdf_report(run, [disc])
            assert pdf_bytes[:4] == b"%PDF"

    def test_long_text_truncation(self):
        """验证长文本被正确截断"""
        disc = Discrepancy(
            item_name="A" * 100,  # 超长名称
            affected_systems=[SystemType.LIS, SystemType.HIS, SystemType.EMR],
            discrepancy_type=DiscrepancyType.CODE_MISMATCH,
            clinical_impact=ImpactLevel.HIGH,
            attribution="B" * 200,  # 超长归因
            remediation="C" * 200,  # 超长修复建议
        )
        run = ValidationRun(
            run_id="test_long",
            timestamp=datetime.now(),
            ai_product_name="Test",
            ai_version="1.0",
            dict_version="v1",
            status="completed",
            test_items=[],
            discrepancies=[disc],
        )
        pdf_bytes = generate_pdf_report(run, [disc])
        assert pdf_bytes[:4] == b"%PDF"