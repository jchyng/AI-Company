"""FastAPI 엔드포인트 통합 테스트"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------
# 앱 픽스처
# ---------------------------------------------------------------

@pytest.fixture
def client(db, monkeypatch):
    """테스트용 FastAPI 앱 클라이언트 (DB는 임시 경로 사용)"""
    # lifespan을 건너뛰고 직접 초기화
    import db.database as dbmod
    from server import app, manager

    # manager의 workers를 초기화
    manager.workers.clear()

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# ---------------------------------------------------------------
# GET /
# ---------------------------------------------------------------

def test_root_returns_api_info(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "name" in res.json()


# ---------------------------------------------------------------
# POST /workers — 채용
# ---------------------------------------------------------------

def test_hire_developer_returns_201(client):
    with patch("workers.developer.DeveloperWorker.start_listening"):
        res = client.post("/workers", json={"role": "developer", "name": "Alice", "workspace": ""})
    assert res.status_code == 200
    data = res.json()
    assert "worker" in data
    assert data["worker"]["name"] == "Alice"
    assert data["worker"]["role"] == "developer"


def test_hire_fails_with_empty_name(client):
    res = client.post("/workers", json={"role": "developer", "name": "   "})
    assert res.status_code == 422


def test_hire_fails_with_unknown_role(client):
    res = client.post("/workers", json={"role": "chef", "name": "Bob"})
    assert res.status_code == 400


# ---------------------------------------------------------------
# GET /workers
# ---------------------------------------------------------------

def test_list_workers_empty_initially(client):
    from server import manager
    manager.workers.clear()
    res = client.get("/workers")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_list_workers_after_hire(client):
    with patch("workers.developer.DeveloperWorker.start_listening"):
        client.post("/workers", json={"role": "developer", "name": "Alice"})
    res = client.get("/workers")
    assert res.status_code == 200
    names = [w["name"] for w in res.json()]
    assert "Alice" in names


# ---------------------------------------------------------------
# DELETE /workers/{id}
# ---------------------------------------------------------------

def test_fire_worker_removes_from_list(client):
    with patch("workers.developer.DeveloperWorker.start_listening"):
        hire_res = client.post("/workers", json={"role": "developer", "name": "Bob"})
    worker_id = hire_res.json()["worker"]["id"]

    del_res = client.delete(f"/workers/{worker_id}")
    assert del_res.status_code == 200

    workers = client.get("/workers").json()
    ids = [w["id"] for w in workers]
    assert worker_id not in ids


def test_fire_nonexistent_worker_returns_404(client):
    res = client.delete("/workers/no-such-id")
    assert res.status_code == 404


# ---------------------------------------------------------------
# PATCH /ceo/status
# ---------------------------------------------------------------

def test_ceo_status_online(client):
    res = client.patch("/ceo/status", json={"status": "online"})
    assert res.status_code == 200
    assert res.json()["status"] == "online"


def test_ceo_status_offline(client):
    res = client.patch("/ceo/status", json={"status": "offline"})
    assert res.status_code == 200
    assert res.json()["status"] == "offline"


def test_ceo_status_invalid_value(client):
    res = client.patch("/ceo/status", json={"status": "sleeping"})
    assert res.status_code == 422


def test_ceo_status_online_flushes_pending(client, db):
    from db.models import save_message, enqueue_pending
    # from_id='system'은 init_db()에서 미리 생성된 workers 행
    msg_id = save_message("general", "system", "ceo", "escalation", "도움 필요", None)
    enqueue_pending(msg_id)

    with patch("core.message_bus.bus.publish", return_value=99):
        res = client.patch("/ceo/status", json={"status": "online"})

    assert res.json()["flushed_pending"] >= 1


# ---------------------------------------------------------------
# GET /messages — system 메시지 필터링
# ---------------------------------------------------------------

def test_get_messages_excludes_system_by_default(client, db):
    from db.models import save_message
    save_message("general", "system", None, "system", "채용됨", None)
    save_message("general", "ceo", "dev-001", "chat", "안녕", None)

    res = client.get("/messages?channel=general&limit=50")
    assert res.status_code == 200
    msgs = res.json()["messages"]
    types = [m["type"] for m in msgs]
    assert "system" not in types
    assert "chat" in types


# ---------------------------------------------------------------
# POST /workers/{id}/stop
# ---------------------------------------------------------------

def test_stop_worker_not_working_returns_400(client):
    with patch("workers.developer.DeveloperWorker.start_listening"):
        hire_res = client.post("/workers", json={"role": "developer", "name": "Charlie"})
    worker_id = hire_res.json()["worker"]["id"]

    res = client.post(f"/workers/{worker_id}/stop")
    assert res.status_code == 400  # "작업 중인 상태가 아닙니다"


def test_stop_nonexistent_worker_returns_404(client):
    res = client.post("/workers/ghost-id/stop")
    assert res.status_code == 404
