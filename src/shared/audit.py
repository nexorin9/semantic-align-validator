"""审计日志记录器 — 符合医院内审要求的操作轨迹追溯。"""
from __future__ import annotations

import csv
from datetime import datetime, date
from enum import Enum
from pathlib import Path
from typing import Optional


class AuditOperation(Enum):
    """操作类型枚举（医院内审标准）。"""
    VALIDATION_START = "VALIDATION_START"
    VALIDATION_COMPLETE = "VALIDATION_COMPLETE"
    VALIDATION_FAIL = "VALIDATION_FAIL"
    EXTRACT_START = "EXTRACT_START"
    EXTRACT_COMPLETE = "EXTRACT_COMPLETE"
    EXTRACT_FAIL = "EXTRACT_FAIL"
    COMPARE_START = "COMPARE_START"
    COMPARE_COMPLETE = "COMPARE_COMPLETE"
    COMPARE_FAIL = "COMPARE_FAIL"
    GRADE_START = "GRADE_START"
    GRADE_COMPLETE = "GRADE_COMPLETE"
    GRADE_FAIL = "GRADE_FAIL"
    REPORT_GENERATED = "REPORT_GENERATED"
    API_REQUEST = "API_REQUEST"
    USER_LOGIN = "USER_LOGIN"


_AUDIT_FIELDNAMES = [
    "timestamp",
    "run_id",
    "operation",
    "operator",
    "ai_product_name",
    "ai_version",
    "dict_version",
    "detail",
    "status",
]


class AuditLogger:
    """审计日志记录器，按日期分文件，写入 logs/audit_<YYYY-MM-DD>.csv。"""

    def __init__(
        self,
        logs_dir: str | Path = "logs",
        operator: str = "system",
    ) -> None:
        self.logs_dir = Path(logs_dir)
        self.operator = operator
        self._current_date: Optional[date] = None
        self._writer: Optional[csv.DictWriter] = None
        self._file: Optional[Path] = None
        self._opener: Optional[object] = None

    def _ensure_writer(self) -> None:
        """确保当日日志文件已打开。"""
        today = date.today()
        if self._current_date != today:
            self._current_date = today
            self.logs_dir.mkdir(parents=True, exist_ok=True)
            log_path = self.logs_dir / f"audit_{today.isoformat()}.csv"
            mode = "a" if log_path.exists() else "w"
            self._file = log_path
            opener = open(log_path, mode, encoding="utf-8", newline="")
            writer = csv.DictWriter(opener, fieldnames=_AUDIT_FIELDNAMES)
            if mode == "w":
                writer.writeheader()
            self._writer = writer
            self._opener = opener

    def log(
        self,
        operation: AuditOperation,
        run_id: str = "",
        ai_product_name: str = "",
        ai_version: str = "",
        dict_version: str = "",
        detail: str = "",
        status: str = "OK",
    ) -> None:
        """写入一条审计日志。"""
        self._ensure_writer()
        assert self._writer is not None
        self._writer.writerow({
            "timestamp": datetime.now().isoformat(),
            "run_id": run_id,
            "operation": operation.value,
            "operator": self.operator,
            "ai_product_name": ai_product_name,
            "ai_version": ai_version,
            "dict_version": dict_version,
            "detail": detail,
            "status": status,
        })
        self._opener.flush()

    def close(self) -> None:
        """关闭当前日志文件句柄。"""
        if getattr(self, "_opener", None) is not None:
            self._opener.close()
            self._opener = None
            self._writer = None


# 全局默认实例（CLI/单例使用）
_default_logger: Optional[AuditLogger] = None


def get_logger(
    logs_dir: str | Path = "logs",
    operator: str = "system",
) -> AuditLogger:
    """获取全局审计日志记录器单例。"""
    global _default_logger
    if _default_logger is None:
        _default_logger = AuditLogger(logs_dir=logs_dir, operator=operator)
    return _default_logger


def reset_logger() -> None:
    """重置全局单例（主要用于测试）。"""
    global _default_logger
    if _default_logger is not None:
        _default_logger.close()
    _default_logger = None