import sqlite3
from pathlib import Path
from datetime import datetime


def get_db(db_path: str = "data/validation.db") -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS validation_runs (
            run_id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            ai_product_name TEXT NOT NULL,
            ai_version TEXT NOT NULL,
            dict_version TEXT NOT NULL,
            status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS test_items (
            item_id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            name TEXT NOT NULL,
            ner_confidence REAL NOT NULL,
            FOREIGN KEY (run_id) REFERENCES validation_runs(run_id)
        );

        CREATE TABLE IF NOT EXISTS discrepancies (
            disc_id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            item_id INTEGER NOT NULL,
            system TEXT NOT NULL,
            discrepancy_type TEXT NOT NULL,
            clinical_impact TEXT NOT NULL,
            FOREIGN KEY (run_id) REFERENCES validation_runs(run_id),
            FOREIGN KEY (item_id) REFERENCES test_items(item_id)
        );

        CREATE INDEX IF NOT EXISTS idx_runs_timestamp ON validation_runs(timestamp);
        CREATE INDEX IF NOT EXISTS idx_discrepancies_run ON discrepancies(run_id);
    """)
    conn.commit()


def create_run(conn: sqlite3.Connection, run_id: str, ai_product_name: str,
               ai_version: str, dict_version: str, status: str = "pending") -> None:
    conn.execute(
        "INSERT INTO validation_runs (run_id, timestamp, ai_product_name, ai_version, dict_version, status) VALUES (?, ?, ?, ?, ?, ?)",
        (run_id, datetime.now().isoformat(), ai_product_name, ai_version, dict_version, status)
    )
    conn.commit()
