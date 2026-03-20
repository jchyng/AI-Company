"""MessageBus 단위 테스트"""

import asyncio
import threading
import time

import pytest
from core.message_bus import MessageBus


@pytest.fixture
def bus(db):
    """테스트마다 독립된 MessageBus 인스턴스"""
    return MessageBus()


# ------------------------------------------------------------------
# 구독/해제
# ------------------------------------------------------------------

def test_subscribe_returns_queue(bus):
    q = bus.subscribe("w1")
    assert q is not None


def test_subscribe_same_id_returns_same_queue(bus):
    q1 = bus.subscribe("w1")
    q2 = bus.subscribe("w1")
    assert q1 is q2


def test_unsubscribe_removes_worker(bus):
    bus.subscribe("w1")
    bus.unsubscribe("w1")
    # 재구독하면 새 Queue 반환
    q_new = bus.subscribe("w1")
    assert q_new is not None


# ------------------------------------------------------------------
# publish → Worker 라우팅
# ------------------------------------------------------------------

def test_publish_to_specific_worker(bus):
    q = bus.subscribe("w1")
    bus.subscribe("w2")

    bus.publish("ceo", "chat", "안녕 w1", to_id="w1")

    msg = q.get(timeout=1)
    assert msg["body"] == "안녕 w1"
    assert msg["to_id"] == "w1"


def test_publish_broadcast_to_all_subscribers(bus):
    q1 = bus.subscribe("w1")
    q2 = bus.subscribe("w2")

    bus.publish("ceo", "chat", "전체공지")

    msg1 = q1.get(timeout=1)
    msg2 = q2.get(timeout=1)
    assert msg1["body"] == "전체공지"
    assert msg2["body"] == "전체공지"


def test_publish_returns_message_id(bus):
    msg_id = bus.publish("ceo", "chat", "테스트")
    assert isinstance(msg_id, int) and msg_id > 0


def test_publish_metadata_included(bus):
    q = bus.subscribe("w1")
    meta = {"worker_id": "w1", "status": "working"}
    bus.publish("system", "system", "상태변경", to_id="w1", metadata=meta)

    msg = q.get(timeout=1)
    assert msg["metadata"] == meta


# ------------------------------------------------------------------
# WebSocket 브로드캐스트 (asyncio)
# ------------------------------------------------------------------

def test_ws_broadcast(bus):
    loop = asyncio.new_event_loop()
    bus.set_event_loop(loop)

    received = []

    async def run():
        q = bus.connect_ws()
        # 다른 스레드에서 publish
        threading.Thread(
            target=lambda: bus.publish("ceo", "chat", "ws테스트"),
            daemon=True,
        ).start()
        payload = await asyncio.wait_for(q.get(), timeout=2)
        received.append(payload)
        bus.disconnect_ws(q)

    loop.run_until_complete(run())
    loop.close()

    assert len(received) == 1
    import json
    msg = json.loads(received[0])
    assert msg["body"] == "ws테스트"


def test_ws_disconnect_removes_queue(bus):
    loop = asyncio.new_event_loop()
    bus.set_event_loop(loop)

    async def run():
        q = bus.connect_ws()
        bus.disconnect_ws(q)

    loop.run_until_complete(run())
    loop.close()

    with bus._lock:
        assert len(bus._ws_queues) == 0
