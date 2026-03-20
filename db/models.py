"""DB CRUD 헬퍼 - Workers 테이블"""

from db.database import get_conn


def save_worker(worker_id: str, role: str, name: str,
                project: str, workspace: str, status: str, created_at: str):
    """Worker 신규 저장"""
    with get_conn() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO workers
               (id, role, name, project, workspace, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (worker_id, role, name, project, workspace, status, created_at),
        )


def update_worker_status(worker_id: str, status: str):
    """Worker 상태 갱신"""
    with get_conn() as conn:
        conn.execute(
            "UPDATE workers SET status = ? WHERE id = ?",
            (status, worker_id),
        )


def delete_worker(worker_id: str):
    """Worker 삭제"""
    with get_conn() as conn:
        conn.execute("DELETE FROM workers WHERE id = ?", (worker_id,))


def load_all_workers() -> list[dict]:
    """저장된 모든 Worker 메타데이터 로드"""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, role, name, project, workspace, status, created_at FROM workers"
        ).fetchall()
    return [dict(row) for row in rows]
