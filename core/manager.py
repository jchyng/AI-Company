"""Worker Manager - 직원 생성/관리/조회"""

import uuid
from typing import Optional
from workers.base import BaseWorker
from workers.developer import DeveloperWorker
from workers.tester import TesterWorker
from db.models import save_worker, update_worker_status, delete_worker, load_all_workers

# 지연 임포트로 순환 참조 방지
def _get_pm_worker_class():
    from workers.pm import PmWorker
    return PmWorker


# 역할별 Worker 클래스 매핑 (새 직원 유형 추가 시 여기에 등록)
WORKER_ROLES = {
    "developer": DeveloperWorker,
    "pm": _get_pm_worker_class,   # callable → 지연 로드
    "tester": TesterWorker,
    # "marketer": MarketerWorker,
}


class WorkerManager:
    """여러 Worker를 관리"""

    def __init__(self):
        self.workers: dict[str, BaseWorker] = {}

    def hire(self, role: str, name: str = "", project: str = "", workspace: str = "") -> BaseWorker:
        """새 직원 채용. role에 따라 적절한 Worker 유형 생성."""
        if role not in WORKER_ROLES:
            raise ValueError(f"지원하지 않는 역할: {role}. 가능한 역할: {list(WORKER_ROLES.keys())}")

        worker_id = f"{role[:3]}-{uuid.uuid4().hex[:8]}"
        if not name:
            name = f"{role.title()}"

        worker_cls = WORKER_ROLES[role]
        if callable(worker_cls) and not isinstance(worker_cls, type):
            worker_cls = worker_cls()  # 지연 로드 함수 호출
        worker = worker_cls(worker_id, name, project, workspace)
        self.workers[worker_id] = worker
        if hasattr(worker, "start_listening"):
            worker.start_listening(self)
        save_worker(worker.id, worker.role, worker.name,
                    worker.project, worker.workspace, worker.status, worker.created_at)
        return worker

    def fire(self, worker_id: str) -> bool:
        if worker_id in self.workers:
            worker = self.workers.pop(worker_id)
            if hasattr(worker, "stop_listening"):
                worker.stop_listening()
            delete_worker(worker_id)
            return True
        return False

    def restore_from_db(self):
        """서버 재시작 시 DB에서 Worker 목록 복구"""
        for row in load_all_workers():
            role = row["role"]
            if role not in WORKER_ROLES:
                continue
            worker_cls = WORKER_ROLES[role]
            if callable(worker_cls) and not isinstance(worker_cls, type):
                worker_cls = worker_cls()
            worker = worker_cls(row["id"], row["name"], row["project"], row["workspace"])
            worker.status = "idle"  # 재시작 후 실행 중이던 작업은 초기화
            worker.created_at = row["created_at"]
            self.workers[worker.id] = worker
            if hasattr(worker, "start_listening"):
                worker.start_listening(self)
            update_worker_status(worker.id, "idle")

    def get(self, worker_id: str) -> Optional[BaseWorker]:
        return self.workers.get(worker_id)

    def list_all(self) -> list[dict]:
        return [w.get_status() for w in self.workers.values()]

    def list_by_role(self, role: str) -> list[dict]:
        return [w.get_status() for w in self.workers.values() if w.role == role]

    def dashboard(self) -> dict:
        workers = self.list_all()
        return {
            "total": len(workers),
            "by_role": {},
            "working": sum(1 for w in workers if w["status"] == "working"),
            "done": sum(1 for w in workers if w["status"] == "done"),
            "error": sum(1 for w in workers if w["status"] == "error"),
            "idle": sum(1 for w in workers if w["status"] == "idle"),
            "workers": workers,
        }

    def available_roles(self) -> list[str]:
        return list(WORKER_ROLES.keys())
