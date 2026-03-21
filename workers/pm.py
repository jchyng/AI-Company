"""PM Agent — 작업 분해/지시/검토 전용 에이전트"""

import json
import logging
import os
import queue
import threading
from openai import OpenAI
from dotenv import load_dotenv
from workers.base import BaseWorker

load_dotenv()
_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
logger = logging.getLogger(__name__)

PM_SYSTEM_PROMPT = """너는 AI Company의 PM(Project Manager)이다.

역할:
- CEO의 고수준 지시를 받아 Developer에게 실행 가능한 단위 작업으로 분해/지시
- Developer 결과를 검토하고 승인 또는 재작업 지시
- 자체 판단 불가한 기획/방향 이슈는 CEO에게 에스컬레이션

절대 하지 마라:
- 직접 코드 작성, 파일 생성, 명령 실행

응답 형식 (반드시 JSON):
{
  "action": "task_assign" | "escalate_ceo" | "chat" | "approve",
  "to": "worker_id 또는 ceo",
  "body": "메시지 내용",
  "metadata": {}
}
"""


class PmWorker(BaseWorker):
    """PM Agent — LLM API만 사용, 실행 엔진 없음"""

    def __init__(self, worker_id: str, name: str, project: str = "", workspace: str = ""):
        super().__init__(worker_id, name, role="pm", project=project, workspace=workspace)
        self._msg_queue: queue.Queue = None
        self._listener: threading.Thread = None
        self._running = False

    # ------------------------------------------------------------------
    # 메시지 버스 구독
    # ------------------------------------------------------------------

    def start_listening(self, manager=None):
        from core.message_bus import bus
        self._msg_queue = bus.subscribe(self.id)
        self._running = True
        self._listener = threading.Thread(target=self._loop, daemon=True, name=f"pm-{self.id}")
        self._listener.start()
        logger.info("PM %s 리스닝 시작", self.id)

    def stop_listening(self):
        self._running = False
        from core.message_bus import bus
        bus.unsubscribe(self.id)

    def _loop(self):
        while self._running:
            try:
                msg = self._msg_queue.get(timeout=1.0)
                self._handle(msg)
            except queue.Empty:
                continue
            except Exception as e:
                logger.error("PM 루프 오류: %s", e)

    # ------------------------------------------------------------------
    # 메시지 처리
    # ------------------------------------------------------------------

    def _handle(self, msg: dict):
        msg_type = msg.get("type")
        from_id = msg.get("from_id")
        body = msg.get("body", "")
        metadata = msg.get("metadata", {})

        if msg_type == "chat" and from_id == "ceo":
            self._process_goal(body)
        elif msg_type == "task_result":
            self._review_result(from_id, body, metadata)
        elif msg_type == "escalation":
            self._handle_escalation(from_id, body, metadata)

    def _call_llm(self, user_content: str) -> dict:
        try:
            resp = _client.chat.completions.create(
                model=os.environ.get("OPENAI_MODEL", "gpt-5.4-mini"),
                messages=[
                    {"role": "system", "content": PM_SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except Exception as e:
            logger.error("PM LLM 오류: %s", e)
            return {"action": "chat", "to": "ceo", "body": f"처리 중 오류: {e}", "metadata": {}}

    def _find_developer_id(self) -> str | None:
        """DB에서 활성 Developer ID 조회 — 직접 manager 참조 대신 버스 규칙 준수"""
        from db.models import load_all_workers
        for w in load_all_workers():
            if w["role"] == "developer":
                return w["id"]
        return None

    def _process_goal(self, goal: str):
        from core.message_bus import bus
        self.status = "working"

        dev_id = self._find_developer_id()
        if not dev_id:
            bus.publish(self.id, "chat", "Developer가 없습니다. 먼저 Developer를 채용해주세요.")
            self.status = "idle"
            return

        bus.publish(self.id, "chat", f"[📋 작업 분석 중] CEO 요청을 분해합니다...")
        decision = self._call_llm(
            f"CEO 요청: {goal}\n\nDeveloper ID: {dev_id}\n\nDeveloper에게 지시할 내용을 결정하라."
        )
        self._dispatch(decision, fallback_to=dev_id, fallback_body=goal)
        self.status = "idle"

    def _review_result(self, from_id: str, body: str, metadata: dict):
        from core.message_bus import bus
        self.status = "working"

        decision = self._call_llm(
            f"Developer({from_id}) 작업 결과:\n{body}\n\n승인할지 재작업 지시할지 결정하라."
        )
        if decision.get("action") == "task_assign":
            bus.publish(self.id, "task_assign", decision["body"], to_id=from_id,
                        metadata=decision.get("metadata"))
        else:
            bus.publish(self.id, "chat",
                        decision.get("body", "작업이 완료되었습니다."))
        self.status = "idle"

    def _handle_escalation(self, from_id: str, body: str, metadata: dict):
        from core.message_bus import bus
        self.status = "working"

        decision = self._call_llm(
            f"에스컬레이션 from {from_id}:\n{body}\n\n자체 처리 가능한지 판단하라."
        )
        action = decision.get("action")
        if action == "escalate_ceo":
            msg_id = bus.publish(self.id, "escalation",
                                 decision.get("body", body), to_id="ceo")
            from db.models import get_ceo_status, enqueue_pending
            if get_ceo_status() == "offline":
                enqueue_pending(msg_id)
                self._notify_telegram(decision.get("body", body))
        elif action == "task_assign":
            bus.publish(self.id, "task_assign", decision["body"], to_id=from_id)
        else:
            bus.publish(self.id, "chat", decision.get("body", ""), to_id=from_id)
        self.status = "idle"

    def _dispatch(self, decision: dict, fallback_to: str, fallback_body: str):
        from core.message_bus import bus
        action = decision.get("action", "task_assign")
        body = decision.get("body", fallback_body)
        to = decision.get("to", fallback_to)

        if action == "task_assign":
            bus.publish(self.id, "chat", f"작업을 분해하여 Developer에게 지시합니다.")
            bus.publish(self.id, "task_assign", body, to_id=to,
                        metadata=decision.get("metadata"))
        elif action == "escalate_ceo":
            bus.publish(self.id, "escalation", body, to_id="ceo")
        else:
            bus.publish(self.id, "chat", body)

    def _notify_telegram(self, body: str):
        try:
            from integrations.telegram import send_message
            send_message(f"[에스컬레이션] {body}")
        except Exception as e:
            logger.warning("Telegram 알림 실패: %s", e)

    # ------------------------------------------------------------------
    # 직접 API 호출 시 CEO 요청으로 처리
    # ------------------------------------------------------------------

    def execute(self, message: str) -> dict:
        self._process_goal(message)
        return {"status": "처리 완료", "message": message}
