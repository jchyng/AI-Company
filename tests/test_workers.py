"""Worker 단위 테스트"""

import threading
from unittest.mock import MagicMock, patch, call

import pytest
from workers.base import BaseWorker


# ------------------------------------------------------------------
# 테스트용 Stub Worker
# ------------------------------------------------------------------

class StubWorker(BaseWorker):
    """execute() 구현만 추가한 최소 Worker"""
    def __init__(self, worker_id="test-001", name="Tester", role="developer"):
        super().__init__(worker_id, name, role)

    def execute(self, message: str) -> dict:
        return {"ok": True, "message": message}


# ------------------------------------------------------------------
# 기본 속성
# ------------------------------------------------------------------

def test_initial_status_is_idle():
    w = StubWorker()
    assert w.status == "idle"


def test_get_status_returns_dict():
    w = StubWorker()
    s = w.get_status()
    assert s["id"] == "test-001"
    assert s["name"] == "Tester"
    assert s["role"] == "developer"
    assert s["status"] == "idle"


# ------------------------------------------------------------------
# status setter
# ------------------------------------------------------------------

def test_status_setter_updates_db(db):
    """status 변경 시 DB update 호출"""
    with patch("db.models.update_worker_status") as mock_update:
        w = StubWorker()
        w.status = "working"
        mock_update.assert_called_with("test-001", "working")


def test_status_setter_publishes_to_bus(db):
    """status 변경 시 bus.publish 호출 (metadata 포함)"""
    with patch("db.models.update_worker_status"):
        with patch("core.message_bus.bus") as mock_bus:
            w = StubWorker()
            w.status = "working"

            mock_bus.publish.assert_called_once()
            _, kwargs = mock_bus.publish.call_args
            assert kwargs.get("msg_type") == "system" or mock_bus.publish.call_args[0][1] == "system"
            # metadata에 worker_id와 status 포함 확인
            call_kwargs = mock_bus.publish.call_args[1] if mock_bus.publish.call_args[1] else {}
            call_args = mock_bus.publish.call_args[0] if mock_bus.publish.call_args[0] else ()
            # publish(from_id, msg_type, body, metadata=...)
            metadata = call_kwargs.get("metadata") or {}
            assert metadata.get("worker_id") == "test-001"
            assert metadata.get("status") == "working"


def test_status_setter_silently_ignores_bus_error(db):
    """bus 오류 발생해도 setter는 정상 동작"""
    with patch("db.models.update_worker_status"):
        with patch("core.message_bus.bus") as mock_bus:
            mock_bus.publish.side_effect = RuntimeError("bus down")
            w = StubWorker()
            w.status = "working"  # 예외 없이 완료
            assert w._status == "working"


def test_status_setter_silently_ignores_db_error():
    """DB 미초기화 상태에서 setter 예외 없이 동작"""
    with patch("core.message_bus.bus"):
        w = StubWorker()
        w.status = "working"
        assert w._status == "working"


# ------------------------------------------------------------------
# stop()
# ------------------------------------------------------------------

def test_stop_sets_status_to_idle(db):
    with patch("db.models.update_worker_status"):
        with patch("core.message_bus.bus"):
            w = StubWorker()
            w._status = "working"
            w.stop()
            assert w._status == "idle"


# ------------------------------------------------------------------
# 대화 관리
# ------------------------------------------------------------------

def test_new_conversation_increments(db):
    with patch("db.models.update_worker_status"):
        with patch("core.message_bus.bus"):
            w = StubWorker()
            c1 = w.new_conversation()
            c2 = w.new_conversation()
            assert c1.id != c2.id
            assert len(w.conversations) == 2
            assert w.current_conv is c2


def test_execute_returns_result(db):
    with patch("db.models.update_worker_status"):
        with patch("core.message_bus.bus"):
            w = StubWorker()
            result = w.execute("hello")
            assert result["ok"] is True
