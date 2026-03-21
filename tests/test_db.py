"""DB 레이어 단위 테스트"""

import pytest
from db.models import (
    save_worker, update_worker_status, delete_worker, load_all_workers,
    save_message, load_messages,
    get_ceo_status, set_ceo_status,
    enqueue_pending, load_pending, resolve_pending,
)


# ------------------------------------------------------------------
# Workers CRUD
# ------------------------------------------------------------------

def test_save_and_load_worker(db):
    from datetime import datetime
    save_worker("dev-001", "developer", "Alice", "proj", "/ws", "idle", datetime.now().isoformat())
    workers = load_all_workers()
    ids = [w["id"] for w in workers]
    assert "dev-001" in ids


def test_update_worker_status(db):
    from datetime import datetime
    save_worker("dev-001", "developer", "Bob", "", "", "idle", datetime.now().isoformat())
    update_worker_status("dev-001", "working")
    workers = {w["id"]: w for w in load_all_workers()}
    assert workers["dev-001"]["status"] == "working"


def test_delete_worker(db):
    from datetime import datetime
    save_worker("dev-del", "developer", "Del", "", "", "idle", datetime.now().isoformat())
    delete_worker("dev-del")
    ids = [w["id"] for w in load_all_workers()]
    assert "dev-del" not in ids


def test_init_db_seeds_ceo_and_system(db):
    """init_db 시 ceo, system, general 채널이 자동 생성되어야 함"""
    ids = [w["id"] for w in load_all_workers()]
    assert "ceo" in ids
    assert "system" in ids


# ------------------------------------------------------------------
# Messages
# ------------------------------------------------------------------

def test_save_and_load_message(db):
    msg_id = save_message("general", "ceo", None, "chat", "안녕", None)
    assert isinstance(msg_id, int) and msg_id > 0

    msgs = load_messages("general")
    bodies = [m["body"] for m in msgs]
    assert "안녕" in bodies


def test_load_messages_after_cursor(db):
    id1 = save_message("general", "ceo", None, "chat", "첫번째", None)
    id2 = save_message("general", "ceo", None, "chat", "두번째", None)
    save_message("general", "ceo", None, "chat", "세번째", None)

    msgs = load_messages("general", after=id1, limit=10)
    bodies = [m["body"] for m in msgs]
    assert "첫번째" not in bodies
    assert "두번째" in bodies
    assert "세번째" in bodies


def test_load_messages_limit(db):
    for i in range(10):
        save_message("general", "ceo", None, "chat", f"msg{i}", None)
    msgs = load_messages("general", limit=3)
    assert len(msgs) == 3


def test_message_metadata_roundtrip(db):
    meta = {"worker_id": "dev-001", "status": "working"}
    save_message("general", "system", None, "system", "상태변경", meta)
    msgs = load_messages("general", include_system=True)
    stored = next(m for m in msgs if m["body"] == "상태변경")
    assert stored["metadata"] == meta


# ------------------------------------------------------------------
# CEO Status
# ------------------------------------------------------------------

def test_ceo_status_default_offline(db):
    assert get_ceo_status() == "offline"


def test_set_ceo_status(db):
    set_ceo_status("online")
    assert get_ceo_status() == "online"
    set_ceo_status("offline")
    assert get_ceo_status() == "offline"


# ------------------------------------------------------------------
# Pending Queue
# ------------------------------------------------------------------

def test_enqueue_and_load_pending(db):
    msg_id = save_message("general", "ceo", None, "escalation", "긴급", None)
    enqueue_pending(msg_id)

    pending = load_pending()
    assert any(p["message_id"] == msg_id for p in pending)


def test_resolve_pending(db):
    msg_id = save_message("general", "ceo", None, "escalation", "해결", None)
    enqueue_pending(msg_id)
    pending = load_pending()
    target = next(p for p in pending if p["message_id"] == msg_id)

    resolve_pending(target["id"])
    pending_after = load_pending()
    assert not any(p["message_id"] == msg_id for p in pending_after)
