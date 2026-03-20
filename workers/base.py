"""Worker 기본 클래스 - 모든 직원 유형의 공통 인터페이스"""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
from core.conversation import Conversation


class BaseWorker(ABC):
    """모든 Worker(Developer, PM, Marketer 등)의 기본 클래스"""

    def __init__(self, worker_id: str, name: str, role: str, project: str = "", workspace: str = ""):
        self.id = worker_id
        self.name = name
        self.role = role              # "developer" | "pm" | "marketer"
        self.project = project
        self.workspace = workspace
        self._status = "idle"         # idle | working | done | error
        self.conversations: list[Conversation] = []
        self.current_conv: Optional[Conversation] = None
        self.last_state: Optional[dict] = None
        self.created_at = datetime.now().isoformat()

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str):
        self._status = value
        try:
            from db.models import update_worker_status
            update_worker_status(self.id, value)
        except Exception:
            pass  # DB 미초기화 상태(테스트 등)에서는 무시
        try:
            from core.message_bus import bus
            bus.publish(
                from_id="system",
                msg_type="system",
                body=f"{self.name} 상태 변경: {value}",
                metadata={"worker_id": self.id, "status": value},
                ws_only=True,
            )
        except Exception:
            pass

    def stop(self):
        """현재 작업 중단. 서브클래스에서 오버라이드 가능."""
        self._status = "idle"
        try:
            from db.models import update_worker_status
            update_worker_status(self.id, "idle")
        except Exception:
            pass

    def new_conversation(self) -> Conversation:
        """새 대화 시작"""
        conv_id = f"conv-{uuid.uuid4().hex[:8]}"
        conv = Conversation(conv_id)
        self.conversations.append(conv)
        self.current_conv = conv
        return conv

    @abstractmethod
    def execute(self, message: str) -> dict:
        """작업 실행 - 각 Worker 유형별로 구현"""
        pass

    def get_status(self) -> dict:
        """현재 상태 조회"""
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "project": self.project,
            "workspace": self.workspace,
            "status": self.status,
            "conversations": len(self.conversations),
            "created_at": self.created_at,
        }

    def get_chat_log(self) -> list:
        """현재 대화 이력"""
        if self.current_conv:
            return [m.to_dict() for m in self.current_conv.messages]
        return []

    def get_all_conversations(self) -> list:
        """전체 대화 목록"""
        return [c.to_dict() for c in self.conversations]
