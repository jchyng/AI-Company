"""PM Worker 단위 테스트 — LLM 결정 로직 및 메시지 버스 연동"""

import json
from unittest.mock import MagicMock, patch

import pytest

from workers.pm import PmWorker


# ---------------------------------------------------------------
# 헬퍼
# ---------------------------------------------------------------

def _make_pm(worker_id="pm-001", name="PM") -> PmWorker:
    return PmWorker(worker_id, name)


def _mock_llm_response(**fields):
    defaults = {"action": "task_assign", "to": "dev-001", "body": "작업하세요", "metadata": {}}
    defaults.update(fields)
    return defaults


def _get_publish_types(mock_bus) -> list:
    """publish 호출에서 msg_type 추출 (positional or keyword 모두 처리)"""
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
    expected = {"action": "task_assign", "to": "dev-001", "body": "할 일", "metadata": {}}
    with patch("workers.pm._client") as mock_client:
        msg = MagicMock()
        msg.content = json.dumps(expected)
        choice = MagicMock()
        choice.message = msg
        mock_client.chat.completions.create.return_value = MagicMock(choices=[choice])

        result = pm._call_llm("목표")
    assert result == expected


def test_call_llm_returns_fallback_on_error():
    pm = _make_pm()
    with patch("workers.pm._client") as mock_client:
        mock_client.chat.completions.create.side_effect = Exception("API down")
        result = pm._call_llm("목표")
    assert result["action"] == "chat"
    assert result["to"] == "ceo"


# ---------------------------------------------------------------
# _process_goal
# ---------------------------------------------------------------

def test_process_goal_publishes_task_assign_to_developer(db):
    from db.models import save_worker
    from datetime import datetime
    save_worker("dev-001", "developer", "Alice", "", "", "idle", datetime.now().isoformat())

    pm = _make_pm()
    with patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"), \
         patch.object(pm, "_call_llm", return_value=_mock_llm_response()):
        pm._process_goal("앱을 만들어라")

    assert "task_assign" in _get_publish_types(mock_bus)


def test_process_goal_notifies_when_no_developer(db):
    pm = _make_pm()
    with patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"):
        pm._process_goal("앱을 만들어라")

    bodies = _get_publish_bodies(mock_bus)
    assert any("Developer" in b for b in bodies)


# ---------------------------------------------------------------
# _review_result
# ---------------------------------------------------------------

def test_review_result_approve_publishes_chat(db):
    pm = _make_pm()
    with patch.object(pm, "_call_llm", return_value={"action": "approve", "body": "승인", "metadata": {}}), \
         patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"):
        pm._review_result("dev-001", "완료했습니다", {})

    assert "chat" in _get_publish_types(mock_bus)


def test_review_result_reassign_publishes_task_assign(db):
    pm = _make_pm()
    with patch.object(pm, "_call_llm", return_value={"action": "task_assign", "body": "다시 하세요", "metadata": {}}), \
         patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"):
        pm._review_result("dev-001", "실패했습니다", {})

    assert "task_assign" in _get_publish_types(mock_bus)


# ---------------------------------------------------------------
# _handle_escalation
# ---------------------------------------------------------------

def test_escalation_forwards_to_ceo_when_unresolvable(db):
    pm = _make_pm()
    with patch.object(pm, "_call_llm", return_value={"action": "escalate_ceo", "body": "CEO 결정 필요", "metadata": {}}), \
         patch("core.message_bus.bus") as mock_bus, \
         patch("db.models.update_worker_status"), \
         patch("db.models.get_ceo_status", return_value="online"):
        pm._handle_escalation("dev-001", "모르겠어요", {})

    assert "escalation" in _get_publish_types(mock_bus)


def test_escalation_enqueues_pending_when_ceo_offline(db):
    pm = _make_pm()
    with patch.object(pm, "_call_llm", return_value={"action": "escalate_ceo", "body": "CEO 결정 필요", "metadata": {}}), \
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
    mock_queue = MagicMock()
    with patch("core.message_bus.bus") as mock_bus:
        mock_bus.subscribe.return_value = mock_queue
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
