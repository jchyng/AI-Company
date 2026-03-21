"""PM Worker 단위 테스트 — LLM 결정 로직 및 메시지 버스 연동"""

import json
import queue
import time
from unittest.mock import MagicMock, patch

import pytest

from workers.pm import PmWorker


# ---------------------------------------------------------------
# 헬퍼
# ---------------------------------------------------------------

def _make_pm(worker_id="pm-001", name="PM") -> PmWorker:
    return PmWorker(worker_id, name)


def _get_publish_types(mock_bus) -> list:
    types = []
    for c in mock_bus.publish.call_args_list:
        args, kwargs = c
        if len(args) >= 2:
            types.append(args[1])
        elif "msg_type" in kwargs:
            types.append(kwargs["msg_type"])
    return types


def _get_publish_bodies(mock_bus) -> list:
    bodies = []
    for c in mock_bus.publish.call_args_list:
        args, kwargs = c
        if len(args) >= 3:
            bodies.append(args[2])
        elif "body" in kwargs:
            bodies.append(kwargs["body"])
    return bodies


# ---------------------------------------------------------------
# _find_developer_id
# ---------------------------------------------------------------

def test_find_developer_id_returns_id_when_exists(db):
    from db.models import save_worker
    from datetime import datetime
    save_worker("dev-abc", "developer", "Alice", "", "", "idle", datetime.now().isoformat())

    pm = _make_pm()
    assert pm._find_developer_id() == "dev-abc"


def test_find_developer_id_returns_none_when_empty(db):
    pm = _make_pm()
    assert pm._find_developer_id() is None


def test_find_developer_id_ignores_non_developer(db):
    from db.models import save_worker
    from datetime import datetime
    save_worker("pm-999", "pm", "PM2", "", "", "idle", datetime.now().isoformat())

    pm = _make_pm()
    assert pm._find_developer_id() is None


# ---------------------------------------------------------------
# _call_llm
# ---------------------------------------------------------------

def test_call_llm_returns_parsed_json():
    pm = _make_pm()
    expected = {"tasks": ["태스크1", "태스크2"], "summary": "계획"}
    with patch("workers.pm._client") as mock_client:
        msg = MagicMock()
        msg.content = json.dumps(expected)
        choice = MagicMock()
        choice.message = msg
        mock_client.chat.completions.create.return_value = MagicMock(choices=[choice])

        result = pm._call_llm("system prompt", "user content")
    assert result == expected


def test_call_llm_returns_error_dict_on_exception():
    pm = _make_pm()
    with patch("workers.pm._client") as mock_client:
        mock_client.chat.completions.create.side_effect = Exception("API down")
        result = pm._call_llm("system", "user")
    assert "error" in result


# ---------------------------------------------------------------
# _process_goal — 작업 분해 및 순차 실행
# ---------------------------------------------------------------

def test_process_goal_publishes_task_assign_to_developer(db):
    from db.models import save_worker
    from datetime import datetime
    save_worker("dev-001", "developer", "Alice", "", "", "idle", datetime.now().isoformat())

    pm = _make_pm()
    # _wait_for_task_result가 즉시 결과 반환하도록 모킹
    fake_result = {"type": "task_result", "body": "완료", "metadata": {}}
    decomp = {"tasks": ["hello.py 만들기"], "summary": "파일 생성"}
    review = {"decision": "approve", "feedback": "완료됨"}

    with patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"), \
         patch.object(pm, "_call_llm", side_effect=[decomp, review]), \
         patch.object(pm, "_wait_for_task_result", return_value=fake_result):
        pm._process_goal("hello.py를 만들어라")

    types = _get_publish_types(mock_bus)
    assert "task_assign" in types


def test_process_goal_notifies_when_no_developer(db):
    pm = _make_pm()
    with patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"):
        pm._process_goal("앱을 만들어라")

    bodies = _get_publish_bodies(mock_bus)
    assert any("Developer" in b for b in bodies)


def test_process_goal_escalates_when_tasks_empty(db):
    from db.models import save_worker
    from datetime import datetime
    save_worker("dev-001", "developer", "Alice", "", "", "idle", datetime.now().isoformat())

    pm = _make_pm()
    # 태스크 없음 = PM 판단 불가
    decomp = {"tasks": [], "summary": "CEO 결정 필요"}

    with patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"), \
         patch.object(pm, "_call_llm", return_value=decomp):
        pm._process_goal("전략적 방향 결정")

    types = _get_publish_types(mock_bus)
    assert "escalation" in types


def test_process_goal_requests_redo_on_failed_result(db):
    from db.models import save_worker
    from datetime import datetime
    save_worker("dev-001", "developer", "Alice", "", "", "idle", datetime.now().isoformat())

    pm = _make_pm()
    fake_result = {"type": "task_result", "body": "error: 실패", "metadata": {}}
    decomp = {"tasks": ["태스크1"], "summary": "작업"}
    review_redo = {"decision": "redo", "feedback": "오류 수정 필요"}
    review_approve = {"decision": "approve", "feedback": "완료"}

    with patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"), \
         patch.object(pm, "_call_llm", side_effect=[decomp, review_redo, review_approve]), \
         patch.object(pm, "_wait_for_task_result", return_value=fake_result):
        pm._process_goal("태스크 실행")

    types = _get_publish_types(mock_bus)
    # redo → task_assign이 두 번 (첫 번째 + 재작업)
    assert types.count("task_assign") >= 2


# ---------------------------------------------------------------
# _wait_for_task_result
# ---------------------------------------------------------------

def test_wait_for_task_result_returns_message():
    pm = _make_pm()
    pm._msg_queue = queue.Queue()
    msg = {"type": "task_result", "body": "완료", "metadata": {}}
    pm._msg_queue.put(msg)

    result = pm._wait_for_task_result(timeout=2)
    assert result == msg


def test_wait_for_task_result_skips_non_result_messages():
    pm = _make_pm()
    pm._msg_queue = queue.Queue()
    pm._msg_queue.put({"type": "chat", "body": "무시"})
    pm._msg_queue.put({"type": "task_result", "body": "결과", "metadata": {}})

    result = pm._wait_for_task_result(timeout=2)
    assert result["type"] == "task_result"


def test_wait_for_task_result_returns_none_on_timeout():
    pm = _make_pm()
    pm._msg_queue = queue.Queue()

    result = pm._wait_for_task_result(timeout=1)
    assert result is None


# ---------------------------------------------------------------
# _handle_escalation
# ---------------------------------------------------------------

def test_escalation_forwards_to_ceo_when_unresolvable(db):
    pm = _make_pm()
    review = {"decision": "escalate_ceo", "body": "CEO 결정 필요"}

    with patch.object(pm, "_call_llm", return_value=review), \
         patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"), \
         patch("db.models.get_ceo_status", return_value="online"):
        pm._handle_escalation("dev-001", "모르겠어요", {})

    assert "escalation" in _get_publish_types(mock_bus)


def test_escalation_enqueues_pending_when_ceo_offline(db):
    pm = _make_pm()
    review = {"decision": "escalate_ceo", "body": "CEO 결정 필요"}

    with patch.object(pm, "_call_llm", return_value=review), \
         patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"), \
         patch("db.models.get_ceo_status", return_value="offline"), \
         patch("db.models.enqueue_pending") as mock_enqueue, \
         patch.object(pm, "_notify_telegram"):
        mock_bus.publish.return_value = 42
        pm._handle_escalation("dev-001", "모르겠어요", {})

    mock_enqueue.assert_called_once_with(42)


# ---------------------------------------------------------------
# start_listening / stop_listening
# ---------------------------------------------------------------

def test_start_listening_subscribes_to_bus():
    pm = _make_pm()
    with patch("core.message_bus.bus") as mock_bus:
        mock_bus.subscribe.return_value = queue.Queue()
        pm.start_listening()
    mock_bus.subscribe.assert_called_once_with("pm-001")
    assert pm._running is True


def test_stop_listening_unsubscribes():
    pm = _make_pm()
    pm._running = True
    with patch("core.message_bus.bus") as mock_bus:
        pm.stop_listening()
    mock_bus.unsubscribe.assert_called_once_with("pm-001")
    assert pm._running is False
