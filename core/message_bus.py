"""메시지 버스 — Worker 간 통신의 유일한 인터페이스"""

import asyncio
import json
import logging
import queue
import threading
from typing import Optional

logger = logging.getLogger(__name__)


class MessageBus:
    """
    모든 Worker 간 통신의 중앙 허브.

    - publish()는 동기 (Worker 스레드에서 호출 가능)
    - Worker는 subscribe()로 threading.Queue 획득 → poll
    - WebSocket 클라이언트는 connect_ws()로 asyncio.Queue 획득 → await
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._worker_queues: dict[str, queue.Queue] = {}   # worker_id → Queue
        self._ws_queues: list[asyncio.Queue] = []          # WS 클라이언트 큐 목록
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    # ------------------------------------------------------------------
    # 이벤트 루프 등록 (서버 시작 시 1회)
    # ------------------------------------------------------------------

    def set_event_loop(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop

    # ------------------------------------------------------------------
    # Worker 구독
    # ------------------------------------------------------------------

    def subscribe(self, worker_id: str) -> queue.Queue:
        """Worker 큐 등록. 반환된 Queue에서 메시지를 poll."""
        with self._lock:
            if worker_id not in self._worker_queues:
                self._worker_queues[worker_id] = queue.Queue()
        logger.debug("%s 구독 등록", worker_id)
        return self._worker_queues[worker_id]

    def unsubscribe(self, worker_id: str):
        with self._lock:
            self._worker_queues.pop(worker_id, None)

    # ------------------------------------------------------------------
    # WebSocket 클라이언트
    # ------------------------------------------------------------------

    def connect_ws(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        with self._lock:
            self._ws_queues.append(q)
        return q

    def disconnect_ws(self, q: asyncio.Queue):
        with self._lock:
            try:
                self._ws_queues.remove(q)
            except ValueError:
                pass

    # ------------------------------------------------------------------
    # 메시지 발행 (동기)
    # ------------------------------------------------------------------

    def publish(self, from_id: str, msg_type: str, body: str,
                to_id: Optional[str] = None,
                metadata: Optional[dict] = None,
                channel_id: str = "general",
                ws_only: bool = False) -> int:
        """
        메시지 발행.
        1. DB 저장
        2. 수신자 Worker 큐에 적재 (ws_only=True 이면 생략)
        3. 모든 WebSocket 큐에 브로드캐스트
        """
        from db.models import save_message

        msg_id = save_message(channel_id, from_id, to_id, msg_type, body, metadata)

        message = {
            "id": msg_id,
            "channel_id": channel_id,
            "from_id": from_id,
            "to_id": to_id,
            "type": msg_type,
            "body": body,
            "metadata": metadata or {},
        }

        with self._lock:
            if not ws_only:
                if to_id:
                    if to_id in self._worker_queues:
                        self._worker_queues[to_id].put(message)
                else:
                    for q in self._worker_queues.values():
                        q.put(message)
            ws_queues = list(self._ws_queues)

        # WebSocket 브로드캐스트 (thread-safe)
        payload = json.dumps(message, ensure_ascii=False)
        if self._loop and self._loop.is_running():
            for q in ws_queues:
                self._loop.call_soon_threadsafe(q.put_nowait, payload)

        logger.info("publish from=%s type=%s to=%s | %.80s",
                    from_id, msg_type, to_id or "ALL", body)
        return msg_id


# 싱글톤
bus = MessageBus()
