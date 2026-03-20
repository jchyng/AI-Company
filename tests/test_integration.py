"""통합 테스트 — PM → Developer 메시지 흐름"""

import time
import threading
from unittest.mock import patch, MagicMock

import pytest
from core.message_bus import MessageBus
from core.manager import WorkerManager


# ------------------------------------------------------------------
# 픽스처
# ------------------------------------------------------------------

@pytest.fixture
def isolated_bus(db):
    """독립된 MessageBus 인스턴스 (싱글톤 오염 방지)"""
    bus = MessageBus()
    with patch("core.message_bus.bus", bus):
        yield bus


@pytest.fixture
def manager(db, isolated_bus):
    return WorkerManager()


# ------------------------------------------------------------------
# 메시지 버스 라우팅 통합
# ------------------------------------------------------------------

def test_hire_worker_and_message_reaches_subscriber(manager, isolated_bus):
    """채용 후 bus.subscribe로 메시지 수신 확인"""
    with patch("db.models.update_worker_status"), \
         patch("workers.developer.OpenAI"):
        dev = manager.hire("developer", name="Dev1")

    q = isolated_bus.subscribe(dev.id)
    isolated_bus.publish("ceo", "chat", "테스트 메시지", to_id=dev.id)

    msg = q.get(timeout=1)
    assert msg["body"] == "테스트 메시지"
    assert msg["from_id"] == "ceo"
    assert msg["to_id"] == dev.id


def test_fire_worker_removes_from_manager(manager, isolated_bus):
    """해고 후 manager에서 제거 확인"""
    with patch("db.models.update_worker_status"), \
         patch("workers.developer.OpenAI"):
        dev = manager.hire("developer", name="Dev2")

    dev_id = dev.id
    manager.fire(dev_id)
    assert manager.get(dev_id) is None


def test_pm_receives_message_from_ceo(manager, isolated_bus):
    """PM이 CEO 메시지 수신 확인 (LLM 모킹)"""
    mock_response = MagicMock()
    mock_response.choices[0].message.content = (
        '{"action": "chat", "to": "ceo", "body": "처리중", "metadata": {}}'
    )

    with patch("db.models.update_worker_status"), \
         patch("workers.pm.OpenAI") as mock_openai:
        mock_openai.return_value.chat.completions.create.return_value = mock_response
        pm = manager.hire("pm", name="PM1")

    # PM 큐에서 메시지 수신 확인
    pm_q = isolated_bus.subscribe(pm.id)
    isolated_bus.publish("ceo", "chat", "프로젝트 시작", to_id=pm.id)

    msg = pm_q.get(timeout=1)
    assert msg["type"] == "chat"
    assert msg["from_id"] == "ceo"


def test_dashboard_reflects_hired_workers(manager, isolated_bus):
    """dashboard가 채용된 workers 수를 정확히 반영"""
    with patch("db.models.update_worker_status"), \
         patch("workers.developer.OpenAI"):
        manager.hire("developer", name="DevA")
        manager.hire("developer", name="DevB")

    d = manager.dashboard()
    assert d["total"] == 2


# ------------------------------------------------------------------
# PM → Developer 메시지 흐름 (LLM 완전 모킹)
# ------------------------------------------------------------------

def test_pm_dispatches_task_to_developer(manager, isolated_bus):
    """PM이 task_result 수신 후 Developer에게 task_assign 발행"""
    dev_received = []
    ready = threading.Event()

    # Developer 채용 (실제 실행 안 함)
    with patch("db.models.update_worker_status"), \
         patch("workers.developer.OpenAI"):
        dev = manager.hire("developer", name="Dev")

    # PM LLM 응답 모킹 (task_assign 반환)
    assign_response = MagicMock()
    assign_response.choices[0].message.content = (
        f'{{"action": "task_assign", "to": "{dev.id}", '
        f'"body": "hello.txt를 생성하라", "metadata": {{}}}}'
    )

    with patch("db.models.update_worker_status"), \
         patch("workers.pm.OpenAI") as mock_openai:
        mock_openai.return_value.chat.completions.create.return_value = assign_response
        pm = manager.hire("pm", name="PM")

    # Developer 큐 직접 구독 (메시지 캡처)
    dev_q = isolated_bus.subscribe(dev.id)

    # CEO가 PM에게 목표 전달
    isolated_bus.publish("ceo", "chat", "hello.txt를 만들어라", to_id=pm.id)

    # PM 처리 대기 — broadcast chat 등 중간 메시지 건너뛰고 task_assign 탐색
    import queue as _queue
    deadline = time.time() + 5
    task_assign_msg = None
    while time.time() < deadline:
        try:
            m = dev_q.get(timeout=0.5)
            if m["type"] == "task_assign":
                task_assign_msg = m
                break
        except _queue.Empty:
            continue

    assert task_assign_msg is not None, "task_assign 메시지를 수신하지 못함"
    assert task_assign_msg["from_id"] == pm.id
    assert "hello.txt" in task_assign_msg["body"]
