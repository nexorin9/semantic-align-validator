"""测试 shared/db.py 数据库操作"""
import sqlite3
import tempfile
from pathlib import Path
from datetime import datetime

from src.shared.db import get_db, init_schema, create_run


def test_get_db_creates_parent_directory():
    """验证 get_db 自动创建父目录"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "subdir" / "validation.db"
        conn = get_db(str(db_path))
        assert db_path.parent.exists()
        conn.close()


def test_get_db_returns_row_factory():
    """验证连接使用 Row factory"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_db(str(db_path))
        assert conn.row_factory == sqlite3.Row
        conn.close()


def test_init_schema_creates_tables():
    """验证 init_schema 创建所有表"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_db(str(db_path))
        init_schema(conn)

        # 验证表存在
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [row[0] for row in cursor.fetchall()]
        assert "validation_runs" in tables
        assert "test_items" in tables
        assert "discrepancies" in tables
        conn.close()


def test_init_schema_creates_indexes():
    """验证 init_schema 创建索引"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_db(str(db_path))
        init_schema(conn)

        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'"
        )
        indexes = [row[0] for row in cursor.fetchall()]
        assert "idx_runs_timestamp" in indexes
        assert "idx_discrepancies_run" in indexes
        conn.close()


def test_create_run_inserts_record():
    """验证 create_run 插入记录"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_db(str(db_path))
        init_schema(conn)

        create_run(conn, "run_001", "TestAI", "1.0", "v1", "completed")

        cursor = conn.execute("SELECT * FROM validation_runs WHERE run_id = ?", ("run_001",))
        row = cursor.fetchone()
        assert row is not None
        assert row["ai_product_name"] == "TestAI"
        assert row["ai_version"] == "1.0"
        assert row["dict_version"] == "v1"
        assert row["status"] == "completed"
        assert row["timestamp"] is not None
        conn.close()


def test_create_run_default_status():
    """验证 create_run 默认状态为 pending"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_db(str(db_path))
        init_schema(conn)

        create_run(conn, "run_002", "TestAI", "1.0", "v1")
        cursor = conn.execute("SELECT status FROM validation_runs WHERE run_id = ?", ("run_002",))
        row = cursor.fetchone()
        assert row["status"] == "pending"
        conn.close()


def test_create_run_timestamp_is_isoformat():
    """验证时间戳为 ISO 格式"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        conn = get_db(str(db_path))
        init_schema(conn)

        create_run(conn, "run_003", "TestAI", "1.0", "v1")
        cursor = conn.execute("SELECT timestamp FROM validation_runs WHERE run_id = ?", ("run_003",))
        row = cursor.fetchone()
        ts = row["timestamp"]
        # 验证可以解析为 datetime
        datetime.fromisoformat(ts)
        conn.close()