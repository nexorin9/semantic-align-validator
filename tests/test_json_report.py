"""JSON 差异报告生成器测试"""
import json
from datetime import datetime
from src.shared.types import ValidationRun, TestItem, Discrepancy, ImpactLevel, DiscrepancyType, SystemType
from src.reporter.json_report import generate_json_report, save_json_report, JSONReportEncoder


def test_json_report_structure():
    """验证 JSON 报告结构完整性"""
    # 构建测试数据
    run = ValidationRun(
        run_id="test_run_001",
        timestamp=datetime(2025, 1, 15, 10, 30, 0),
        ai_product_name="AI诊断助手",
        ai_version="2.1.0",
        dict_version="v202501",
        status="completed",
        test_items=[
            TestItem(name="空腹血糖", normalized_name="空腹血糖", ner_confidence=1.0),
            TestItem(name="ALT", normalized_name="ALT", ner_confidence=0.8),
        ],
        discrepancies=[
            Discrepancy(
                item_name="空腹血糖",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.HIGH,
                attribution="项目仅在HIS系统有编码记录",
                remediation="主数据治理",
                matched_codes={}
            ),
            Discrepancy(
                item_name="ALT",
                affected_systems=[SystemType.LIS, SystemType.EMR],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.MEDIUM,
                attribution="项目在多个系统中存在编码，但编码值不一致",
                remediation="AI侧适配",
                matched_codes={SystemType.LIS: "ALT001", SystemType.EMR: "ALT002"}
            )
        ]
    )

    frequencies = {"空腹血糖": 5, "ALT": 2}
    report_json = generate_json_report(run, frequencies, operator="测试操作员")

    # 解析 JSON
    report = json.loads(report_json)

    # 验证顶层字段
    assert "report_id" in report
    assert "run_id" in report
    assert "timestamp" in report
    assert "validation_time" in report
    assert "summary" in report
    assert "audit" in report
    assert "discrepancies" in report

    # 验证摘要字段
    summary = report["summary"]
    assert summary["total_discrepancies"] == 2
    assert summary["high_impact"] == 1
    assert summary["medium_impact"] == 1
    assert summary["low_impact"] == 0
    assert summary["total_test_items"] == 2

    # 验证审计字段
    audit = report["audit"]
    assert audit["ai_product_name"] == "AI诊断助手"
    assert audit["ai_version"] == "2.1.0"
    assert audit["dict_version"] == "v202501"
    assert audit["operator"] == "测试操作员"

    # 验证差异项字段
    discrepancies = report["discrepancies"]
    assert len(discrepancies) == 2

    # 第一项（高频高影响应排第一）
    first_disc = discrepancies[0]
    assert first_disc["item_name"] == "空腹血糖"
    assert "affected_systems" in first_disc
    assert first_disc["discrepancy_type"] == "missing_in_system"
    assert first_disc["clinical_impact"] == "high"
    assert "attribution" in first_disc
    assert "remediation" in first_disc
    assert "priority" in first_disc


def test_json_report_empty_discrepancies():
    """验证无差异项时的报告生成"""
    run = ValidationRun(
        run_id="test_run_empty",
        timestamp=datetime.now(),
        ai_product_name="TestAI",
        ai_version="1.0",
        dict_version="v1",
        status="completed",
        test_items=[],
        discrepancies=[]
    )

    report_json = generate_json_report(run)
    report = json.loads(report_json)

    assert report["summary"]["total_discrepancies"] == 0
    assert report["discrepancies"] == []


def test_json_report_field_correctness():
    """验证各字段内容正确性"""
    run = ValidationRun(
        run_id="field_test",
        timestamp=datetime(2025, 3, 20, 14, 0, 0),
        ai_product_name="智能检验分析",
        ai_version="3.0.1",
        dict_version="2025Q1",
        status="completed",
        test_items=[
            TestItem(name="血红蛋白", normalized_name="血红蛋白", ner_confidence=1.0)
        ],
        discrepancies=[
            Discrepancy(
                item_name="血红蛋白",
                affected_systems=[SystemType.HIS, SystemType.LIS, SystemType.EMR, SystemType.INSURANCE],
                discrepancy_type=DiscrepancyType.UNIT_MISMATCH,
                clinical_impact=ImpactLevel.LOW,
                attribution="单位不一致",
                remediation="AI侧适配",
                matched_codes={}
            )
        ]
    )

    report_json = generate_json_report(run, operator="field_test_operator")
    report = json.loads(report_json)

    # 验证 affected_systems 包含所有系统
    disc = report["discrepancies"][0]
    assert set(disc["affected_systems"]) == {"his", "lis", "emr", "insurance"}

    # 验证审计字段完整性
    assert report["audit"]["ai_product_name"] == "智能检验分析"
    assert report["audit"]["ai_version"] == "3.0.1"
    assert report["audit"]["dict_version"] == "2025Q1"
    assert report["audit"]["operator"] == "field_test_operator"


def test_json_encoder_handles_datetime():
    """验证 JSONEncoder 正确序列化 datetime"""
    run = ValidationRun(
        run_id="encoder_test",
        timestamp=datetime(2025, 6, 1, 8, 0, 0),
        ai_product_name="Test",
        ai_version="1.0",
        dict_version="v1",
        status="completed",
        test_items=[],
        discrepancies=[]
    )

    report_json = generate_json_report(run)
    # 不应抛出异常
    report = json.loads(report_json)
    assert "timestamp" in report


def test_priority_ordering():
    """验证差异项按优先级排序（高频高影响优先）"""
    run = ValidationRun(
        run_id="priority_test",
        timestamp=datetime.now(),
        ai_product_name="Test",
        ai_version="1.0",
        dict_version="v1",
        status="completed",
        test_items=[],
        discrepancies=[
            Discrepancy(
                item_name="低频低影响",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.LOW,
                attribution="",
                remediation=""
            ),
            Discrepancy(
                item_name="高频高影响",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.HIGH,
                attribution="",
                remediation=""
            ),
            Discrepancy(
                item_name="中频中影响",
                affected_systems=[SystemType.HIS],
                discrepancy_type=DiscrepancyType.MISSING_IN_SYSTEM,
                clinical_impact=ImpactLevel.MEDIUM,
                attribution="",
                remediation=""
            )
        ]
    )

    frequencies = {"高频高影响": 10, "中频中影响": 5, "低频低影响": 1}
    report_json = generate_json_report(run, frequencies)
    report = json.loads(report_json)

    # 第一项应为高频高影响
    assert report["discrepancies"][0]["item_name"] == "高频高影响"
    # 最后一项应为低频低影响
    assert report["discrepancies"][-1]["item_name"] == "低频低影响"


def test_json_report_encoder_datetime():
    """验证 JSONEncoder.default 正确处理 datetime 对象"""
    from src.reporter.json_report import JSONReportEncoder

    encoder = JSONReportEncoder()
    dt = datetime(2025, 6, 15, 10, 30, 0)
    result = encoder.default(dt)
    assert result == "2025-06-15T10:30:00"


def test_json_report_encoder_enum():
    """验证 JSONEncoder.default 正确处理 Enum 对象"""
    from src.reporter.json_report import JSONReportEncoder

    encoder = JSONReportEncoder()
    result = encoder.default(ImpactLevel.HIGH)
    assert result == "high"


def test_json_report_encoder_unknown_type():
    """验证 JSONEncoder.default 对未知类型抛出 TypeError"""
    import pytest
    from src.reporter.json_report import JSONReportEncoder

    encoder = JSONReportEncoder()

    class UnknownType:
        pass

    # UnknownType 不是 datetime/Enum，应抛出 TypeError
    with pytest.raises(TypeError):
        encoder.default(UnknownType())


def test_save_json_report_to_file(tmp_path):
    """验证 JSON 报告保存到文件"""
    from src.reporter.json_report import save_json_report

    run = ValidationRun(
        run_id="save_test",
        timestamp=datetime.now(),
        ai_product_name="Test",
        ai_version="1.0",
        dict_version="v1",
        status="completed",
        test_items=[],
        discrepancies=[]
    )

    output_file = tmp_path / "report.json"
    save_json_report(run, str(output_file), operator="test_operator")

    assert output_file.exists()
    content = output_file.read_text(encoding="utf-8")
    report = json.loads(content)
    assert report["run_id"] == "save_test"
    assert report["audit"]["operator"] == "test_operator"


def test_json_report_with_matched_codes():
    """验证 matched_codes 正确序列化为字符串键"""
    run = ValidationRun(
        run_id="matched_codes_test",
        timestamp=datetime.now(),
        ai_product_name="Test",
        ai_version="1.0",
        dict_version="v1",
        status="completed",
        test_items=[],
        discrepancies=[
            Discrepancy(
                item_name="血糖",
                affected_systems=[SystemType.HIS, SystemType.LIS],
                discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                clinical_impact=ImpactLevel.HIGH,
                attribution="编码不一致",
                remediation="主数据治理",
                matched_codes={SystemType.HIS: "GLU001", SystemType.LIS: "GLU002"},
            )
        ]
    )

    report_json = generate_json_report(run)
    report = json.loads(report_json)

    disc = report["discrepancies"][0]
    assert "his" in disc["matched_codes"]
    assert "lis" in disc["matched_codes"]
    assert disc["matched_codes"]["his"] == "GLU001"
    assert disc["matched_codes"]["lis"] == "GLU002"
