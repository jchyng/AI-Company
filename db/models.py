"""DB CRUD 헬퍼"""

import json
from typing import Optional
from db.database import get_conn


# ------------------------------------------------------------------
# Workers
# ------------------------------------------------------------------

def save_worker(worker_id: str, role: str, name: str,
                project: str, workspace: str, status: str, created_at: str):
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO workers
               (id, role, name, project, workspace, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (worker_id, role, name, project, workspace, status, created_at),
        )


def update_worker_status(worker_id: str, status: str):
    with get_conn() as conn:
        conn.execute("UPDATE workers SET status = ? WHERE id = ?", (status, worker_id))


def delete_worker(worker_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM workers WHERE id = ?", (worker_id,))


def load_all_workers() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, role, name, project, workspace, status, created_at FROM workers"
        ).fetchall()
    return [dict(row) for row in rows]


# ------------------------------------------------------------------
# Messages
# ------------------------------------------------------------------

def save_message(channel_id: str, from_id: str, to_id: Optional[str],
                 msg_type: str, body: str, metadata: Optional[dict]) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO messages (channel_id, from_id, to_id, type, body, metadata)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (channel_id, from_id, to_id, msg_type, body,
             json.dumps(metadata, ensure_ascii=False) if metadata else None),
        )
        return cur.lastrowid


def load_messages(channel_id: str, after: int = 0, limit: int = 50,
                  include_system: bool = False) -> list[dict]:
    type_clause = "" if include_system else "AND type != 'system'"
    with get_conn() as conn:
        rows = conn.execute(
            f"""SELECT id, channel_id, from_id, to_id, type, body, metadata, created_at
               FROM messages WHERE channel_id = ? AND id > ? {type_clause}
               ORDER BY id ASC LIMIT ?""",
            (channel_id, after, limit),
        ).fetchall()
    result = []
    for row in rows:
        d = dict(row)
        if d["metadata"]:
            d["metadata"] = json.loads(d["metadata"])
        result.append(d)
    return result


# ------------------------------------------------------------------
# CEO Status
# ------------------------------------------------------------------

def get_ceo_status() -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT status FROM ceo_status WHERE id = 1").fetchone()
    return row["status"] if row else "offline"


def set_ceo_status(status: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE ceo_status SET status = ?, updated_at = datetime('now') WHERE id = 1",
            (status,),
        )


# ------------------------------------------------------------------
# Pending Queue
# ------------------------------------------------------------------

def enqueue_pending(message_id: int):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO pending_queue (message_id) VALUES (?)",
            (message_id,),
        )


def load_pending() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT pq.id, pq.message_id, pq.created_at,
                      m.from_id, m.type, m.body
               FROM pending_queue pq
               JOIN messages m ON m.id = pq.message_id
               WHERE pq.status = 'pending'
               ORDER BY pq.id ASC""",
        ).fetchall()
    return [dict(row) for row in rows]


def resolve_pending(pending_id: int):
    with get_conn() as conn:
        conn.execute(
            "UPDATE pending_queue SET status = 'delivered', resolved_at = datetime('now') WHERE id = ?",
            (pending_id,),
        )
