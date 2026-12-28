"""SQLite database initialization and connection helpers."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import DB_PATH, ensure_directories

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS shipments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_code TEXT NOT NULL UNIQUE,
    origin TEXT NOT NULL,
    destination TEXT NOT NULL,
    carrier TEXT NOT NULL,
    expected_cartons INTEGER,
    status TEXT NOT NULL DEFAULT 'Open Investigation',
    data_origin TEXT NOT NULL DEFAULT 'USER_CREATED',
    notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL,
    stage_key TEXT NOT NULL,
    stage_label TEXT NOT NULL,
    stage_order INTEGER NOT NULL,
    document_type TEXT NOT NULL,
    quantity INTEGER,
    unit TEXT NOT NULL DEFAULT 'cartons',
    document_date TEXT,
    remarks TEXT,
    raw_text TEXT,
    extraction_method TEXT NOT NULL DEFAULT 'manual',
    ocr_confidence REAL,
    extraction_warnings TEXT NOT NULL DEFAULT '[]',
    data_origin TEXT NOT NULL DEFAULT 'MANUAL_ENTRY',
    user_verified INTEGER NOT NULL DEFAULT 0,
    evidence_class TEXT NOT NULL,
    reliability_rank INTEGER NOT NULL,
    matched_rules TEXT NOT NULL DEFAULT '[]',
    classification_reason TEXT NOT NULL,
    file_name TEXT,
    file_path TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (shipment_id) REFERENCES shipments(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_documents_shipment
    ON documents(shipment_id, stage_order, id);

CREATE TABLE IF NOT EXISTS investigation_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL,
    trigger_event TEXT NOT NULL,
    dispatched_qty INTEGER,
    received_qty INTEGER,
    shortage_qty INTEGER,
    interval_summary TEXT NOT NULL,
    interval_leg_count INTEGER,
    uncertainty_status TEXT NOT NULL,
    recommended_stage TEXT,
    recommended_document TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (shipment_id) REFERENCES shipments(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_snapshots_shipment
    ON investigation_snapshots(shipment_id, id DESC);
"""


def init_db(db_path: Path | None = None) -> None:
    """Create tables if they do not already exist."""
    ensure_directories()
    target = db_path or DB_PATH
    with sqlite3.connect(target) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_SQL)
        conn.commit()


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured with row_factory and foreign keys."""
    target = db_path or DB_PATH
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
