"""Developer Worker - Claude Code CLI를 실행 엔진으로 사용하는 개발자 Agent"""

import logging
import subprocess
import threading
import json
import os
from typing import Annotated, Literal
from typing_extensions import TypedDict
from dotenv import load_dotenv
from openai import OpenAI
from langgraph.graph import StateGraph, START, END
from workers.base import BaseWorker

load_dotenv()
_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
logger = logging.getLogger(__name__)


# =============================================================
# 1. State Schema
# =============================================================

class StepRecord(TypedDict):
    step: int
    node: str
    action: str
    input: str
    reason: str
    summary: str
    success: bool


def _append_list(existing: list, new: list) -> list:
    return existing + new


class DeveloperState(TypedDict):
    goal: str
    action: str
    action_input: str
    reason: str
    completed_task: str
    exec_success: bool
    exec_output: str
    exec_summary: str
    completed: Annotated[list[str], _append_list]
    errors: Annotated[list[str], _append_list]
    step_history: Annotated[list[StepRecord], _append_list]
    iteration: int
    fail_count: int
    consecutive_skip: int
    prev_inputs: Annotated[list[str], _append_list]
    finish_reason: str
    worker_id: str    # 채널 스트리밍용
    worker_name: str  # 채널 스트리밍용


# =============================================================
# 2. 유틸리티
# =============================================================

def _summarize_output(text: str, max_len: int = 500) -> str:
    if not text:
        return "(출력 없음)"
    if len(text) <= max_len:
        return text

    lines = text.strip().split('\n')
    important = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if any(k in s.lower() for k in [
            'error', 'success', 'created', 'wrote', 'fail',
            'output', 'result', 'traceback', 'warning',
            'duplicate', 'not found', 'permission',
            '완료', '생성', '실행', '오류', '에러', '결과', '경고',
            '>>>', '✓', '[ ]', '[✓]', 'added', 'deleted', 'marked',
            '추가', '삭제', '항목'
        ]):
            important.append(s)

    summary = '\n'.join(important)
    if not summary:
        half = max_len // 2
        return text[:half] + "\n...(중략)...\n" + text[-half:]
    if len(summary) > max_len:
        half = max_len // 2
        return summary[:half] + "\n...(중략)...\n" + summary[-half:]
    return summary


# =============================================================
# 3. 시스템 프롬프트
# =============================================================

DEVELOPER_SYSTEM_PROMPT = """너는 Claude Code CLI를 제어하는 자율 에이전트의 두뇌다.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━
실행 환경
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- 너의 명령은 `claude -p "명령" --dangerously-skip-permissions` 로 실행된다
- 비대화형 모드: 한 번 실행 후 종료
- Claude Code는 매우 유능하다. 파일 생성+코드 작성+실행을 한 번에 할 수 있다

━━━━━━━━━━━━━━━━━━━━━━━━━━━━
핵심 판단 규칙 (반드시 따라라)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━

## 매 step에서 이 순서로 판단하라:

1단계: last_summary를 읽어라
  ↓
2단계: 성공인가?
  - "성공", "완료", "created", "정상 동작", "All tests passed" 등이 있으면 → 성공
  - "error", "fail", "warning", "duplicate", "not found" 등이 있으면 → 실패
  ↓
3단계-A: 성공이면
  - completed에 방금 한 작업을 기록하라
  - goal에서 아직 안 한 다음 작업으로 넘어가라
  - 절대 이미 성공한 작업을 다시 하지 마라
  - 절대 성공한 파일을 삭제하지 마라
  ↓
3단계-B: 실패면
  - 에러 원인을 분석하고 수정 명령을 내려라
  - 같은 명령을 반복하지 말고 다른 접근을 써라
  ↓
4단계: goal의 모든 요구사항이 completed에 있으면 → finish

## 절대 하지 마라:
- 성공한 작업을 다시 하기
- 이미 만든 파일을 삭제하고 다시 만들기
- 같은 reason을 2번 이상 쓰기

━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Claude Code 활용 팁
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
- Claude Code는 복잡한 작업도 한 번에 수행 가능하다. 그걸 믿어라.
- 파일 생성과 테스트를 한 프롬프트에 넣어도 된다.
- 검증이 필요하면: "python todo.py list 를 실행해서 결과를 보여줘"
- 기존 데이터 오염이 의심되면: "rm -f todos.json 후 python todo.py add '우유 사기' 실행해"

━━━━━━━━━━━━━━━━━━━━━━━━━━━━
응답 형식
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
반드시 JSON으로만 응답. 다른 텍스트 절대 금지.

{
  "action": "run_claude" | "finish",
  "input": "Claude Code에 전달할 구체적 명령",
  "reason": "판단 이유 (한 줄, 이전과 다른 내용이어야 함)",
  "completed_task": "방금 완료된 작업 (없으면 null)"
}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━
finish 조건 (엄격)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
finish를 선택하려면 아래 모두 충족:
1. last_summary에 error, warning, fail이 없다
2. goal의 모든 요구사항을 테스트하여 정상 출력을 확인했다
3. 최종 테스트(예: list)의 결과가 예상과 일치한다
"""


# =============================================================
# 4. 채널 스트리밍 헬퍼
# =============================================================

def _stream(state: DeveloperState, body: str) -> None:
    """현재 Worker 이름으로 채널에 진행 상황을 실시간 발행."""
    worker_id = state.get("worker_id")
    if not worker_id:
        return
    try:
        from core.message_bus import bus
        bus.publish(worker_id, "chat", body, channel_id="general")
    except Exception:
        pass  # 테스트 환경 등 DB 미초기화 상태에서는 무시


# =============================================================
# 5. LangGraph 노드
# =============================================================

def _controller_node(state: DeveloperState) -> dict:
    iteration = state.get("iteration", 0) + 1

    context = json.dumps({
        "goal": state["goal"],
        "completed": state.get("completed", [])[-7:],
        "last_action": state.get("action_input", ""),
        "last_summary": state.get("exec_summary", ""),
        "errors": state.get("errors", [])[-3:],
        "iteration": iteration,
        "fail_count": state.get("fail_count", 0),
    }, ensure_ascii=False, indent=2)

    try:
        response = _client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-5.4-mini"),
            messages=[
                {"role": "system", "content": DEVELOPER_SYSTEM_PROMPT},
                {"role": "user", "content": f"현재 Agent 상태:\n{context}\n\n다음 행동을 결정하라. JSON으로만 응답."}
            ],
            temperature=0.1,
            max_completion_tokens=500,
            response_format={"type": "json_object"},
        )
        decision = json.loads(response.choices[0].message.content.strip())
    except Exception as e:
        decision = {"action": "finish", "input": f"Controller 오류: {str(e)}",
                     "reason": "API 호출 실패", "completed_task": None}

    logger.info("STEP %d/15 | action=%s | reason=%s",
                iteration, decision.get("action"), decision.get("reason"))

    action = decision.get("action", "finish")
    reason = decision.get("reason", "")
    if action == "finish":
        _stream(state, f"[🏁 Step {iteration}] 완료 판단 — {reason}")
    else:
        inp_preview = decision.get("input", "")[:60]
        _stream(state, f"[🧠 Step {iteration}] {reason}")
        _stream(state, f"[⚙️ 실행 예정] `{inp_preview}`")

    return {
        "action": decision.get("action", "finish"),
        "action_input": decision.get("input", ""),
        "reason": decision.get("reason", ""),
        "completed_task": decision.get("completed_task", ""),
        "iteration": iteration,
        "step_history": [{
            "step": iteration, "node": "controller",
            "action": decision.get("action", "finish"),
            "input": decision.get("input", "")[:100],
            "reason": decision.get("reason", ""),
            "summary": "", "success": True,
        }],
    }


def _guard_node(state: DeveloperState) -> dict:
    action_input = state.get("action_input", "")
    prev_inputs = state.get("prev_inputs", [])
    consecutive_skip = state.get("consecutive_skip", 0)

    if state.get("action") == "finish":
        return {"finish_reason": f"Controller finish: {state.get('reason', '')}"}

    is_duplicate = False
    for prev in prev_inputs:
        if action_input == prev:
            is_duplicate = True
            break
        shorter = min(len(action_input), len(prev))
        if shorter > 20:
            overlap = sum(1 for a, b in zip(action_input[:shorter], prev[:shorter]) if a == b)
            if overlap / shorter > 0.8:
                is_duplicate = True
                break

    if is_duplicate:
        new_skip = consecutive_skip + 1
        logger.warning("유사 명령 반복 감지 (연속 %d회): %s", new_skip, action_input[:60])
        _stream(state, f"[⏭️ Skip] 유사 명령 반복 감지 ({new_skip}회) — 다른 접근 시도 중")
        return {
            "consecutive_skip": new_skip,
            "fail_count": state.get("fail_count", 0) + 1,
            "errors": [f"유사 명령 반복: {action_input[:60]}"],
            "finish_reason": "duplicate_detected" if new_skip >= 3 else "",
            "step_history": [{
                "step": state["iteration"], "node": "guard",
                "action": "skip_duplicate", "input": action_input[:100],
                "reason": "유사 명령 반복", "summary": "", "success": False,
            }],
        }

    return {"consecutive_skip": 0, "prev_inputs": [action_input]}


def _make_executor_node(workspace: str, stop_event: threading.Event, process_holder: list):
    """workspace + stop_event가 바인딩된 executor 노드 생성"""
    cwd = workspace if workspace else None

    def _executor_node(state: DeveloperState) -> dict:
        if stop_event.is_set():
            return {"exec_success": False, "exec_output": "", "exec_summary": "작업이 중단되었습니다"}

        action_input = state.get("action_input", "").strip()
        if not action_input:
            return {"exec_success": False, "exec_output": "",
                    "exec_summary": "실행 오류: action_input이 비어 있습니다"}

        logger.info("실행 workspace=%s | %s", workspace or "CWD", action_input[:100])
        _stream(state, f"[⚙️ 실행 중] `{action_input[:100]}`")

        try:
            proc = subprocess.Popen(
                ["claude", "-p", action_input, "--dangerously-skip-permissions"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", cwd=cwd,
            )
            process_holder.clear()
            process_holder.append(proc)
            try:
                stdout, stderr = proc.communicate(timeout=120)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                return {"exec_success": False, "exec_output": "", "exec_summary": "TIMEOUT: 120초 초과"}
            finally:
                process_holder.clear()

            if stop_event.is_set():
                return {"exec_success": False, "exec_output": "", "exec_summary": "작업이 중단되었습니다"}

            output = (stdout or "").strip()
            error = (stderr or "").strip()
            full = output + ("\n" + error if error else "")
            success = proc.returncode == 0
            summary = _summarize_output(full)
        except Exception as e:
            return {"exec_success": False, "exec_output": "", "exec_summary": f"실행 오류: {str(e)}"}

        if output:
            logger.debug("Output:\n%s", output[:500])

        return {"exec_success": success, "exec_output": output[:1000], "exec_summary": summary}

    return _executor_node


def _evaluator_node(state: DeveloperState) -> dict:
    success = state.get("exec_success", False)
    iteration = state.get("iteration", 0)
    action_input = state.get("action_input", "")
    summary = state.get("exec_summary", "")
    completed_task = state.get("completed_task", "")

    updates = {
        "step_history": [{
            "step": iteration, "node": "evaluator",
            "action": state.get("action", ""), "input": action_input[:100],
            "reason": state.get("reason", ""), "summary": summary[:200],
            "success": success,
        }],
    }

    if success:
        updates["fail_count"] = 0
        completed_items = [f"[Step {iteration}] {action_input[:80]}"]
        if completed_task:
            completed_items.append(completed_task)
        updates["completed"] = completed_items
        logger.info("Step %d 성공", iteration)
        _stream(state, f"[✅ 성공] {summary[:120]}")
    else:
        new_fail = state.get("fail_count", 0) + 1
        updates["fail_count"] = new_fail
        updates["errors"] = [summary[:200]]
        logger.warning("Step %d 실패 (누적: %d회)", iteration, new_fail)
        _stream(state, f"[❌ 실패 {new_fail}/3] {summary[:120]}")
        if new_fail >= 3:
            updates["finish_reason"] = "3회 연속 실패"

    return updates


def _route_after_guard(state: DeveloperState) -> Literal["executor", "__end__"]:
    if state.get("finish_reason", ""):
        return "__end__"
    if state.get("action") == "finish":
        return "__end__"
    return "executor"


def _route_after_evaluator(state: DeveloperState) -> Literal["controller", "__end__"]:
    if state.get("finish_reason"):
        return "__end__"
    if state.get("iteration", 0) >= 15:
        return "__end__"
    if state.get("fail_count", 0) >= 3:
        return "__end__"
    return "controller"


# =============================================================
# 5. 그래프 빌더
# =============================================================

def build_developer_graph(workspace: str = "",
                          stop_event: threading.Event = None,
                          process_holder: list = None):
    """Developer용 LangGraph 조립"""
    stop_event = stop_event or threading.Event()
    process_holder = process_holder if process_holder is not None else []
    graph = StateGraph(DeveloperState)
    graph.add_node("controller", _controller_node)
    graph.add_node("guard", _guard_node)
    graph.add_node("executor", _make_executor_node(workspace, stop_event, process_holder))
    graph.add_node("evaluator", _evaluator_node)
    graph.add_edge(START, "controller")
    graph.add_edge("controller", "guard")
    graph.add_conditional_edges("guard", _route_after_guard)
    graph.add_edge("executor", "evaluator")
    graph.add_conditional_edges("evaluator", _route_after_evaluator)
    return graph.compile()


# =============================================================
# 6. Developer Worker 클래스
# =============================================================

class DeveloperWorker(BaseWorker):
    """Claude Code를 실행 엔진으로 사용하는 Developer"""

    def __init__(self, worker_id: str, name: str, project: str = "", workspace: str = ""):
        super().__init__(worker_id, name, role="developer", project=project, workspace=workspace)
        if workspace:
            os.makedirs(workspace, exist_ok=True)
        self._stop_event = threading.Event()
        self._process_holder: list = []
        self._msg_queue = None
        self._manager = None
        self.app = build_developer_graph(workspace, self._stop_event, self._process_holder)

    def start_listening(self, manager):
        """manager 참조 저장 (PM 탐색 등에 사용)"""
        self._manager = manager

    def stop(self):
        """현재 실행 중인 subprocess와 LangGraph 루프 중단"""
        self._stop_event.set()
        if self._process_holder:
            try:
                self._process_holder[0].kill()
            except Exception:
                pass
        self._status = "idle"
        try:
            from db.models import update_worker_status
            update_worker_status(self.id, "idle")
        except Exception:
            pass
        logger.info("Developer %s 작업 중단됨", self.id)

    def execute(self, message: str) -> dict:
        if not self.current_conv:
            self.new_conversation()

        self.current_conv.add_message("ceo", message)

        # 이전 대화 맥락 포함
        enriched_goal = message
        if len(self.current_conv.messages) > 2:
            context_summary = self.current_conv.get_context_summary()
            enriched_goal = f"""[이전 대화 맥락]
{context_summary}

[현재 요청]
{message}

이전 대화를 참고하여 현재 요청을 수행하라. 이전에 만든 파일이 있으면 그것을 기반으로 작업하라."""

        self._stop_event.clear()
        self.status = "working"

        # PM 구독 (task_assign 메시지 수신 대기)
        from core.message_bus import bus
        self._msg_queue = bus.subscribe(self.id)

        initial_state = {
            "goal": enriched_goal,
            "action": "", "action_input": "", "reason": "",
            "completed_task": "",
            "exec_success": False, "exec_output": "", "exec_summary": "",
            "completed": [], "errors": [], "step_history": [],
            "iteration": 0, "fail_count": 0, "consecutive_skip": 0,
            "prev_inputs": [], "finish_reason": "",
            "worker_id": self.id,
            "worker_name": self.name,
        }

        try:
            final_state = self.app.invoke(initial_state)
            self.last_state = final_state
            has_errors = bool(final_state.get("errors"))
            self.status = "idle"

            summary = final_state.get("finish_reason", "작업 완료")
            completed = final_state.get("completed", [])
            errors = final_state.get("errors", [])
            response = f"완료: {summary}\n수행한 작업: {', '.join(completed)}"
            bus.publish(self.id, "task_result", response, channel_id="general")
            self.current_conv.add_message("developer", response, {
                "iteration": final_state.get("iteration", 0),
                "completed": completed,
                "errors": errors,
            })

            # 메시지 버스로 task_result 발행 (PM이 구독 중일 경우 전달됨)
            from core.message_bus import bus
            pm_workers = [w for w in (self._manager.workers.values()
                                      if self._manager else []) if w.role == "pm"]
            if pm_workers:
                bus.publish(
                    self.id, "task_result",
                    response,
                    to_id=pm_workers[0].id,
                    metadata={"completed": completed, "errors": errors,
                               "status": "error" if has_errors else "done"},
                )
            else:
                # PM 없으면 채널에 결과 공개
                bus.publish(self.id, "chat", response)

            bus.unsubscribe(self.id)
            return final_state

        except Exception as e:
            self.status = "error"
            self.current_conv.add_message("developer", f"오류 발생: {str(e)}")
            from core.message_bus import bus
            bus.publish(self.id, "chat", f"오류 발생: {str(e)}")
            bus.unsubscribe(self.id)
            return {"error": str(e)}

    def get_status(self) -> dict:
        result = super().get_status()
        if self.last_state:
            result.update({
                "iteration": self.last_state.get("iteration", 0),
                "current_action": self.last_state.get("action", ""),
                "last_summary": self.last_state.get("exec_summary", ""),
                "completed_count": len(self.last_state.get("completed", [])),
                "error_count": len(self.last_state.get("errors", [])),
                "fail_count": self.last_state.get("fail_count", 0),
            })
        return result

    def get_history(self) -> list:
        if self.last_state:
            return self.last_state.get("step_history", [])
        return []
