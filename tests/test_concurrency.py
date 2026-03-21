"""동시성 테스트 — WebSocket 구독/해제 중 메시지 발행 레이스 컨디션"""

import asyncio
import threading
import time
from unittest.mock import patch

import pytest

from core.message_bus import MessageBus


# ---------------------------------------------------------------
# 픽스처
# ---------------------------------------------------------------

@pytest.fixture
def fresh_bus(db):
    """독립된 MessageBus 인스턴스 + 이벤트 루프"""
    bus = MessageBus()
    loop = asyncio.new_event_loop()
    bus.set_event_loop(loop)
    t = threading.Thread(target=loop.run_forever, daemon=True)
    t.start()
    yield bus
    loop.call_soon_threadsafe(loop.stop)


# ---------------------------------------------------------------
# 기본 구독 테스트
# ---------------------------------------------------------------

def test_subscribe_returns_queue(fresh_bus):
    q = fresh_bus.subscribe("worker-1")
    assert q is not None
    fresh_bus.unsubscribe("worker-1")


def test_publish_delivers_to_subscriber(fresh_bus, db):
    q = fresh_bus.subscribe("worker-1")
    fresh_bus.publish("ceo", "chat", "안녕", to_id="worker-1")
    msg = q.get(timeout=1.0)
    assert msg["body"] == "안녕"
    fresh_bus.unsubscribe("worker-1")


def test_publish_broadcasts_to_all_when_no_to_id(fresh_bus, db):
    q1 = fresh_bus.subscribe("w1")
    q2 = fresh_bus.subscribe("w2")
    fresh_bus.publish("ceo", "chat", "공지")
    assert q1.get(timeout=1.0)["body"] == "공지"
    assert q2.get(timeout=1.0)["body"] == "공지"
    fresh_bus.unsubscribe("w1")
    fresh_bus.unsubscribe("w2")


# ---------------------------------------------------------------
# WebSocket 동시성 테스트
# ---------------------------------------------------------------

def test_ws_connect_disconnect_during_publish(fresh_bus, db):
    """WebSocket 구독자가 추가/제거되는 동안 publish가 크래시하지 않아야 함"""
    errors = []

    def _publisher():
        for _ in range(50):
            try:
                fresh_bus.publish("ceo", "chat", "ping")
            except Exception as e:
                errors.append(e)
            time.sleep(0.001)

    def _ws_churn():
        for _ in range(20):
            q = fresh_bus.connect_ws()
            time.sleep(0.002)
            fresh_bus.disconnect_ws(q)

    pub_thread = threading.Thread(target=_publisher)
    churn_thread = threading.Thread(target=_ws_churn)

    pub_thread.start()
    churn_thread.start()
    pub_thread.join(timeout=5)
    churn_thread.join(timeout=5)

    assert errors == [], f"publish 중 예외 발생: {errors}"


def test_concurrent_subscribers_all_receive(fresh_bus, db):
    """여러 Worker가 동시에 구독 중일 때 broadcast가 모두에게 전달됨"""
    queues = [fresh_bus.subscribe(f"worker-{i}") for i in range(5)]
    fresh_bus.publish("ceo", "chat", "전체공지")

    received = []
    for q in queues:
        try:
            msg = q.get(timeout=1.0)
            received.append(msg["body"])
        except Exception:
            pass

    assert len(received) == 5
    assert all(r == "전체공지" for r in received)

    for i in range(5):
        fresh_bus.unsubscribe(f"worker-{i}")


def test_unsubscribe_during_publish_no_error(fresh_bus, db):
    """publish 중 구독 해제해도 에러 없어야 함"""
    q = fresh_bus.subscribe("ephemeral")
    errors = []

    def _pub():
        for _ in range(30):
            try:
                fresh_bus.publish("ceo", "chat", "msg")
            except Exception as e:
                errors.append(e)

    t = threading.Thread(target=_pub)
    t.start()
    time.sleep(0.01)
    fresh_bus.unsubscribe("ephemeral")
    t.join(timeout=3)

    assert errors == []


# ---------------------------------------------------------------
# 메시지 순서 테스트
# ---------------------------------------------------------------

def test_messages_delivered_in_order(fresh_bus, db):
    """같은 Worker에게 보낸 메시지는 순서대로 도착해야 함"""
    q = fresh_bus.subscribe("ordered")
    count = 10
    for i in range(count):
        fresh_bus.publish("ceo", "chat", str(i), to_id="ordered")

    received = []
    for _ in range(count):
        msg = q.get(timeout=1.0)
        received.append(int(msg["body"]))

    assert received == list(range(count))
    fresh_bus.unsubscribe("ordered")
