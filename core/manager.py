"""Worker Manager - 직원 생성/관리/조회"""

from typing import Optional
from workers.base import BaseWorker
from workers.developer import DeveloperWorker


# 역할별 Worker 클래스 매핑 (새 직원 유형 추가 시 여기에 등록)
WORKER_ROLES = {
    "developer": DeveloperWorker,
    # "pm": PmWorker,              # 나중에 추가
    # "marketer": MarketerWorker,  # 나중에 추가
}


class WorkerManager:
    """여러 Worker를 관리"""

    def __init__(self):
        self.workers: dict[str, BaseWorker] = {}
        self._counter = 0

    def hire(self, role: str, name: str = "", project: str = "", workspace: str = "") -> BaseWorker:
        """새 직원 채용. role에 따라 적절한 Worker 유형 생성."""
        if role not in WORKER_ROLES:
            raise ValueError(f"지원하지 않는 역할: {role}. 가능한 역할: {list(WORKER_ROLES.keys())}")

        self._counter += 1
        worker_id = f"{role[:3]}-{self._counter}"
        if not name:
            name = f"{role.title()} {self._counter}"

        worker_cls = WORKER_ROLES[role]
        worker = worker_cls(worker_id, name, project, workspace)
        self.workers[worker_id] = worker
        return worker

    def fire(self, worker_id: str) -> bool:
        if worker_id in self.workers:
            del self.workers[worker_id]
            return True
        return False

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
