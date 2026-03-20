"""SQLite 연결 및 DB 초기화"""

import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.environ.get("DB_PATH", "ai_company.db")

_INIT_SQL = """
CREATE TABLE IF NOT EXISTS workers (
    id          TEXT PRIMARY KEY,
    role        TEXT NOT NULL,
    name        TEXT NOT NULL,
    project     TEXT NOT NULL DEFAULT '',
    workspace   TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'idle',
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS channels (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id  TEXT NOT NULL REFERENCES channels(id),
    from_id     TEXT NOT NULL REFERENCES workers(id),
    to_id       TEXT,
    type        TEXT NOT NULL,
    body        TEXT NOT NULL,
    metadata    TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_msg_channel_id ON messages(channel_id, id);

CREATE TABLE IF NOT EXISTS ceo_status (
    id          INTEGER PRIMARY KEY DEFAULT 1,
    status      TEXT NOT NULL DEFAULT 'offline',
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT OR IGNORE INTO ceo_status (id, status) VALUES (1, 'offline');

CREATE TABLE IF NOT EXISTS pending_queue (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id  INTEGER NOT NULL UNIQUE REFERENCES messages(id),
    status      TEXT NOT NULL DEFAULT 'pending',
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_pq_status ON pending_queue(status);

INSERT OR IGNORE INTO workers (id, role, name, status) VALUES ('ceo', 'ceo', 'CEO', 'online');
INSERT OR IGNORE INTO workers (id, role, name, status) VALUES ('system', 'system', 'System', 'online');
INSERT OR IGNORE INTO channels (id, name, description) VALUES ('general', 'general', '전체 채널');
"""


def init_db():
    """테이블 초기화 (없으면 생성)"""
    with get_conn() as conn:
        conn.executescript(_INIT_SQL)


@contextmanager
def get_conn():
    """트랜잭션 포함 SQLite 커넥션 컨텍스트 매니저"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
