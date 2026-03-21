"""Developer Worker 단위 테스트 — LangGraph 노드 및 Worker 클래스"""

import threading
from unittest.mock import MagicMock, patch

import pytest

from workers.developer import (
    DeveloperState,
    DeveloperWorker,
    _controller_node,
    _evaluator_node,
    _guard_node,
    _route_after_evaluator,
    _route_after_guard,
    _summarize_output,
)


# ---------------------------------------------------------------
# 헬퍼
# ---------------------------------------------------------------

def _base_state(**overrides) -> DeveloperState:
    state = {
        "goal": "hello.py 파일을 만들어라",
        "action": "",
        "action_input": "",
        "reason": "",
        "completed_task": "",
        "exec_success": False,
        "exec_output": "",
        "exec_summary": "",
        "completed": [],
        "errors": [],
        "step_history": [],
        "iteration": 0,
        "fail_count": 0,
        "consecutive_skip": 0,
        "prev_inputs": [],
        "finish_reason": "",
    }
    state.update(overrides)
    return state


# ---------------------------------------------------------------
# _summarize_output
# ---------------------------------------------------------------

def test_summarize_short_text_unchanged():
    text = "완료"
    assert _summarize_output(text) == text


def test_summarize_empty_returns_placeholder():
    assert _summarize_output("") == "(출력 없음)"


def test_summarize_long_text_truncated():
    long_text = "x" * 2000
    result = _summarize_output(long_text, max_len=100)
    assert len(result) <= 200  # half+ellipsis+half


def test_summarize_extracts_important_lines():
    text = "\n".join(["일반 줄", "error: 뭔가 실패", "또 다른 줄"])
    result = _summarize_output(text)
    assert "error" in result


# ---------------------------------------------------------------
# _controller_node
# ---------------------------------------------------------------

def _make_llm_response(action="run_claude", inp="echo hello", reason="시작", completed_task=None):
    import json
    content = json.dumps({
        "action": action,
        "input": inp,
        "reason": reason,
        "completed_task": completed_task,
    })
    msg = MagicMock()
    msg.content = content
    choice = MagicMock()
    choice.message = msg
    resp = MagicMock()
    resp.choices = [choice]
    return resp


def test_controller_calls_llm_and_returns_action():
    with patch("workers.developer._client") as mock_client:
        mock_client.chat.completions.create.return_value = _make_llm_response(
            action="run_claude", inp="python --version", reason="버전 확인"
        )
        state = _base_state()
        result = _controller_node(state)

    assert result["action"] == "run_claude"
    assert result["action_input"] == "python --version"
    assert result["reason"] == "버전 확인"
    assert result["iteration"] == 1


def test_controller_increments_iteration():
    with patch("workers.developer._client") as mock_client:
        mock_client.chat.completions.create.return_value = _make_llm_response()
        state = _base_state(iteration=3)
        result = _controller_node(state)
    assert result["iteration"] == 4


def test_controller_falls_back_to_finish_on_api_error():
    with patch("workers.developer._client") as mock_client:
        mock_client.chat.completions.create.side_effect = Exception("API down")
        state = _base_state()
        result = _controller_node(state)
    assert result["action"] == "finish"


def test_controller_records_step_history():
    with patch("workers.developer._client") as mock_client:
        mock_client.chat.completions.create.return_value = _make_llm_response()
        result = _controller_node(_base_state())
    assert len(result["step_history"]) == 1
    assert result["step_history"][0]["node"] == "controller"


# ---------------------------------------------------------------
# _guard_node
# ---------------------------------------------------------------

def test_guard_passes_new_action():
    state = _base_state(action="run_claude", action_input="echo hello", prev_inputs=[])
    result = _guard_node(state)
    assert result.get("finish_reason", "") == ""
    assert result.get("consecutive_skip", 0) == 0


def test_guard_detects_exact_duplicate():
    state = _base_state(
        action="run_claude",
        action_input="echo hello",
        prev_inputs=["echo hello"],
        consecutive_skip=0,
    )
    result = _guard_node(state)
    assert result["consecutive_skip"] == 1
    assert result["fail_count"] == 1


def test_guard_returns_end_on_finish_action():
    state = _base_state(action="finish", action_input="", finish_reason="")
    result = _guard_node(state)
    assert "finish_reason" in result


def test_guard_sets_finish_reason_after_3_skips():
    state = _base_state(
        action="run_claude",
        action_input="echo hi",
        prev_inputs=["echo hi"],
        consecutive_skip=2,
    )
    result = _guard_node(state)
    assert result["finish_reason"] == "duplicate_detected"


# ---------------------------------------------------------------
# _evaluator_node
# ---------------------------------------------------------------

def test_evaluator_success_resets_fail_count():
    state = _base_state(
        exec_success=True,
        iteration=1,
        action_input="touch hello.py",
        exec_summary="완료",
        completed_task="hello.py 생성",
        fail_count=2,
    )
    result = _evaluator_node(state)
    assert result["fail_count"] == 0
    assert len(result["completed"]) > 0


def test_evaluator_failure_increments_fail_count():
    state = _base_state(
        exec_success=False,
        iteration=1,
        action_input="touch hello.py",
        exec_summary="error: permission denied",
        fail_count=0,
    )
    result = _evaluator_node(state)
    assert result["fail_count"] == 1


def test_evaluator_sets_finish_reason_at_3_failures():
    state = _base_state(
        exec_success=False,
        iteration=1,
        action_input="cmd",
        exec_summary="error",
        fail_count=2,
    )
    result = _evaluator_node(state)
    assert result.get("finish_reason") == "3회 연속 실패"


def test_evaluator_records_step_history():
    state = _base_state(exec_success=True, iteration=2, action_input="cmd", exec_summary="ok")
    result = _evaluator_node(state)
    assert result["step_history"][0]["node"] == "evaluator"


# ---------------------------------------------------------------
# 라우팅 함수
# ---------------------------------------------------------------

def test_route_guard_to_executor_when_clean():
    state = _base_state(action="run_claude", finish_reason="")
    assert _route_after_guard(state) == "executor"


def test_route_guard_to_end_when_finish():
    state = _base_state(action="finish", finish_reason="")
    assert _route_after_guard(state) == "__end__"


def test_route_guard_to_end_when_finish_reason():
    state = _base_state(action="run_claude", finish_reason="duplicate_detected")
    assert _route_after_guard(state) == "__end__"


def test_route_evaluator_to_controller():
    state = _base_state(finish_reason="", iteration=1, fail_count=0)
    assert _route_after_evaluator(state) == "controller"


def test_route_evaluator_to_end_at_max_iteration():
    state = _base_state(finish_reason="", iteration=15, fail_count=0)
    assert _route_after_evaluator(state) == "__end__"


def test_route_evaluator_to_end_on_fail_count():
    state = _base_state(finish_reason="", iteration=1, fail_count=3)
    assert _route_after_evaluator(state) == "__end__"


# ---------------------------------------------------------------
# DeveloperWorker.execute()
# ---------------------------------------------------------------

def test_developer_execute_invokes_graph(db, tmp_path):
    with patch("workers.developer._client") as mock_client, \
         patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"):

        mock_client.chat.completions.create.return_value = _make_llm_response(
            action="finish", inp="", reason="완료"
        )
        mock_bus.subscribe.return_value = MagicMock()

        w = DeveloperWorker("dev-001", "Alice", workspace=str(tmp_path))
        result = w.execute("hello.py 파일 만들기")

    assert "finish_reason" in result or "error" in result


def test_developer_stop_sets_stop_event(tmp_path):
    with patch("db.models.update_worker_status"), \
         patch("core.message_bus.bus"):
        w = DeveloperWorker("dev-002", "Bob", workspace=str(tmp_path))
        w.stop()
        assert w._stop_event.is_set()
        assert w._status == "idle"
