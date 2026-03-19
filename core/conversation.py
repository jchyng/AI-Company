"""대화 관리 - Message, Conversation"""

from datetime import datetime


class Message:
    """하나의 대화 메시지"""

    def __init__(self, role: str, content: str, metadata: dict = None):
        self.role = role          # "ceo" | "developer" | "pm" | ...
        self.content = content
        self.metadata = metadata or {}
        self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "content": self.content,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
        }


class Conversation:
    """하나의 대화 세션"""

    def __init__(self, conv_id: str):
        self.id = conv_id
        self.messages: list[Message] = []
        self.created_at = datetime.now().isoformat()

    def add_message(self, role: str, content: str, metadata: dict = None):
        self.messages.append(Message(role, content, metadata))

    def get_context_summary(self, max_messages: int = 10) -> str:
        """최근 대화를 요약해서 컨텍스트로 제공"""
        recent = self.messages[-max_messages:]
        lines = []
        for m in recent:
            lines.append(f"[{m.role}]: {m.content[:200]}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "created_at": self.created_at,
            "message_count": len(self.messages),
            "messages": [m.to_dict() for m in self.messages],
        }
