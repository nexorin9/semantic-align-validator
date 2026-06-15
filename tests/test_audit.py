"""审计日志模块测试"""
import csv
import os
import tempfile
from datetime import date
from pathlib import Path

import pytest

from src.shared.audit import (
    AuditLogger,
    AuditOperation,
    get_logger,
    reset_logger,
    _AUDIT_FIELDNAMES,
)


class TestAuditLogger:
    """AuditLogger 单元测试"""

    def setup_method(self):
        """每个测试前创建临时日志目录"""
        self.temp_dir = tempfile.mkdtemp()
        reset_logger()

    def teardown_method(self):
        """清理全局单例"""
        reset_logger()

    def test_log_writes_csv(self):
        """验证写入 CSV 文件且字段完整"""
        logger = AuditLogger(logs_dir=self.temp_dir, operator="test-op")
        logger.log(
            AuditOperation.VALIDATION_START,
            run_id="run_001",
            ai_product_name="TestAI",
            ai_version="1.0",
            dict_version="v1",
            detail="测试验证",
        )
        logger.close()

        today = date.today().isoformat()
        log_path = Path(self.temp_dir) / f"audit_{today}.csv"
        assert log_path.exists(), f"日志文件未创建: {log_path}"

        with open(log_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 1
        assert rows[0]["run_id"] == "run_001"
        assert rows[0]["operation"] == "VALIDATION_START"
        assert rows[0]["operator"] == "test-op"
        assert rows[0]["ai_product_name"] == "TestAI"
        assert rows[0]["ai_version"] == "1.0"
        assert rows[0]["dict_version"] == "v1"
        assert rows[0]["detail"] == "测试验证"
        assert rows[0]["status"] == "OK"

    def test_log_fail_status(self):
        """验证 FAIL 状态正确记录"""
        logger = AuditLogger(logs_dir=self.temp_dir, operator="test-op")
        logger.log(
            AuditOperation.VALIDATION_FAIL,
            run_id="run_002",
            ai_product_name="TestAI",
            ai_version="1.0",
            dict_version="v1",
            detail="验证失败",
            status="FAIL",
        )
        logger.close()

        today = date.today().isoformat()
        log_path = Path(self.temp_dir) / f"audit_{today}.csv"
        with open(log_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 1
        assert rows[0]["status"] == "FAIL"
        assert rows[0]["operation"] == "VALIDATION_FAIL"

    def test_multiple_ops_same_run(self):
        """验证同一 run_id 多次操作写入同一文件"""
        logger = AuditLogger(logs_dir=self.temp_dir, operator="cli")
        logger.log(AuditOperation.EXTRACT_START, run_id="run_003", detail="开始解析")
        logger.log(AuditOperation.EXTRACT_COMPLETE, run_id="run_003", detail="解析完成")
        logger.log(AuditOperation.COMPARE_START, run_id="run_003", detail="开始比对")
        logger.log(AuditOperation.VALIDATION_COMPLETE, run_id="run_003", detail="完成")
        logger.close()

        today = date.today().isoformat()
        log_path = Path(self.temp_dir) / f"audit_{today}.csv"
        with open(log_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 4
        assert all(r["run_id"] == "run_003" for r in rows)

    def test_get_logger_singleton(self):
        """验证全局单例模式"""
        logger1 = get_logger(logs_dir=self.temp_dir, operator="op1")
        logger2 = get_logger(operator="op2")  # 忽略参数，返回同一实例
        assert logger1 is logger2
        logger1.close()

    def test_csv_header_fields(self):
        """验证 CSV 表头字段顺序"""
        logger = AuditLogger(logs_dir=self.temp_dir, operator="test")
        logger.log(AuditOperation.API_REQUEST, run_id="r1", detail="test")
        logger.close()

        today = date.today().isoformat()
        log_path = Path(self.temp_dir) / f"audit_{today}.csv"
        with open(log_path, encoding="utf-8", newline="") as f:
            header = f.readline().strip()
        assert header == ",".join(_AUDIT_FIELDNAMES)


class TestAuditOperationEnum:
    """操作类型枚举完整性测试"""

    def test_all_expected_operations_exist(self):
        """验证所有预期的操作类型均已定义"""
        expected = [
            "VALIDATION_START",
            "VALIDATION_COMPLETE",
            "VALIDATION_FAIL",
            "EXTRACT_START",
            "EXTRACT_COMPLETE",
            "EXTRACT_FAIL",
            "COMPARE_START",
            "COMPARE_COMPLETE",
            "COMPARE_FAIL",
            "GRADE_START",
            "GRADE_COMPLETE",
            "GRADE_FAIL",
            "REPORT_GENERATED",
            "API_REQUEST",
        ]
        actual = [op.name for op in AuditOperation]
        for op in expected:
            assert op in actual, f"缺少操作类型: {op}"