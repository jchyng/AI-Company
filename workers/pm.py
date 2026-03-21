"""PM Agent — 작업 분해/지시/검토 전용 에이전트"""

import json
import logging
import os
import queue
import threading
import time
from openai import OpenAI
from dotenv import load_dotenv
from workers.base import BaseWorker

load_dotenv()
_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
logger = logging.getLogger(__name__)


PM_DECOMPOSE_PROMPT = """너는 AI Company의 PM이다.
CEO의 고수준 목표를 Developer가 Claude Code로 실행 가능한 순서로 정렬된 태스크 목록으로 분해하라.

응답 형식 (반드시 JSON):
{
  "tasks": [
    "구체적인 작업 지시 1",
    "구체적인 작업 지시 2"
  ],
  "summary": "전체 계획 한 줄 요약"
}

규칙:
- 각 태스크는 Developer가 Claude Code로 단독 실행 가능한 구체적 명령
- 의존성을 고려한 순서로 정렬
- 1~4개의 태스크로 분해 (불필요하게 쪼개지 말 것)
- 자체 판단 불가한 기획/방향 이슈가 있으면 tasks를 빈 배열로, summary에 이유 기술
"""

PM_REVIEW_PROMPT = """너는 AI Company의 PM이다.
Developer의 작업 결과를 검토하고 승인 또는 재작업 지시를 결정하라.

응답 형식 (반드시 JSON):
{
  "decision": "approve" | "redo",
  "feedback": "승인 이유 또는 재작업 지시 (한 문장)"
}

규칙:
- 결과에 error, fail, traceback이 없으면 원칙적으로 approve
- 명백한 실패만 redo (한 번만 재시도 허용)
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
            # _process_goal 내부에서 직접 소비하므로 여기서는 무시
            pass
        elif msg_type == "escalation":
            self._handle_escalation(from_id, body, metadata)

    # ------------------------------------------------------------------
    # LLM 호출
    # ------------------------------------------------------------------

    def _call_llm(self, system_prompt: str, user_content: str) -> dict:
        try:
            resp = _client.chat.completions.create(
                model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except Exception as e:
            logger.error("PM LLM 오류: %s", e)
            return {"error": str(e)}

    # ------------------------------------------------------------------
    # DB 조회
    # ------------------------------------------------------------------

    def _find_developer_id(self) -> str | None:
        """DB에서 활성 Developer ID 조회 — 직접 manager 참조 대신 버스 규칙 준수"""
        from db.models import load_all_workers
        for w in load_all_workers():
            if w["role"] == "developer":
                return w["id"]
        return None

    # ------------------------------------------------------------------
    # 핵심 플로우: 목표 → 분해 → 순차 실행 → 보고
    # ------------------------------------------------------------------

    def _process_goal(self, goal: str):
        from core.message_bus import bus
        self.status = "working"

        dev_id = self._find_developer_id()
        if not dev_id:
            bus.publish(self.id, "chat", "Developer가 없습니다. 먼저 Developer를 채용해주세요.")
            self.status = "idle"
            return

        # 1단계: 작업 분해
        bus.publish(self.id, "chat", "[📋 작업 분석 중] CEO 요청을 태스크로 분해합니다...")
        decomp = self._call_llm(PM_DECOMPOSE_PROMPT, f"CEO 목표: {goal}")

        if "error" in decomp:
            bus.publish(self.id, "chat", f"작업 분해 실패: {decomp['error']}")
            self.status = "idle"
            return

        tasks = decomp.get("tasks", [])
        summary = decomp.get("summary", goal)

        if not tasks:
            # 에스컬레이션 필요 or 판단 불가
            bus.publish(self.id, "escalation", f"PM 판단 불가 — CEO 결정 필요: {summary}", to_id="ceo")
            self.status = "idle"
            return

        task_list = "\n".join(f"  {i+1}. {t}" for i, t in enumerate(tasks))
        bus.publish(self.id, "chat",
                    f"[📋 작업 계획] {summary}\n{task_list}")

        # 2단계: 순차 실행
        completed_tasks = []
        for i, task in enumerate(tasks):
            bus.publish(self.id, "task_assign",
                        f"[{i+1}/{len(tasks)}] {task}",
                        to_id=dev_id,
                        metadata={"task_index": i, "total": len(tasks)})

            # Developer 결과 대기 (최대 180초)
            result = self._wait_for_task_result(timeout=180)
            if result is None:
                bus.publish(self.id, "chat",
                            f"[⏰ 타임아웃] Task {i+1} 응답 없음 — 다음 태스크로 진행")
                continue

            result_body = result.get("body", "")
            result_meta = result.get("metadata", {})

            # 3단계: 결과 검토
            review = self._call_llm(
                PM_REVIEW_PROMPT,
                f"태스크: {task}\n\n결과:\n{result_body[:500]}"
            )
            decision = review.get("decision", "approve")
            feedback = review.get("feedback", "")

            if decision == "redo":
                bus.publish(self.id, "chat",
                            f"[🔄 재작업 요청] {feedback}")
                bus.publish(self.id, "task_assign",
                            f"재작업: {feedback}\n\n원래 태스크: {task}",
                            to_id=dev_id)
                # 재시도 결과 대기 (한 번만)
                retry = self._wait_for_task_result(timeout=180)
                if retry:
                    completed_tasks.append(f"[재작업 완료] {task}")
                else:
                    completed_tasks.append(f"[재작업 타임아웃] {task}")
            else:
                bus.publish(self.id, "chat", f"[✅ Task {i+1} 승인] {feedback}")
                completed_tasks.append(task)

        # 4단계: 완료 보고
        report = "모든 태스크 완료:\n" + "\n".join(f"  - {t}" for t in completed_tasks)
        bus.publish(self.id, "chat", f"[🎉 완료 보고] {report}")
        self.status = "idle"

    def _wait_for_task_result(self, timeout: int = 180) -> dict | None:
        """Developer의 task_result 메시지 대기 (blocking)"""
        if self._msg_queue is None:
            return None
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                msg = self._msg_queue.get(timeout=1.0)
                if msg.get("type") == "task_result":
                    return msg
                # task_result가 아닌 메시지는 버림 (chat, system 등)
                logger.debug("PM 대기 중 무시된 메시지: type=%s", msg.get("type"))
            except queue.Empty:
                continue
        return None

    # ------------------------------------------------------------------
    # 에스컬레이션
    # ------------------------------------------------------------------

    def _handle_escalation(self, from_id: str, body: str, metadata: dict):
        from core.message_bus import bus
        self.status = "working"

        review = self._call_llm(
            "에스컬레이션을 자체 처리할 수 있는지 판단하라. "
            "JSON: {\"decision\": \"self_resolve\" | \"escalate_ceo\", \"body\": \"처리 내용 또는 이유\"}",
            f"에스컬레이션 from {from_id}:\n{body}"
        )
        if review.get("decision") == "escalate_ceo":
            msg_id = bus.publish(self.id, "escalation",
                                 review.get("body", body), to_id="ceo")
            from db.models import get_ceo_status, enqueue_pending
            if get_ceo_status() == "offline":
                enqueue_pending(msg_id)
                self._notify_telegram(review.get("body", body))
        else:
            dev_id = self._find_developer_id()
            if dev_id:
                bus.publish(self.id, "task_assign", review.get("body", body), to_id=dev_id)
            else:
                bus.publish(self.id, "chat", review.get("body", "처리 완료"))
        self.status = "idle"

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
