"""pytest 공통 픽스처"""

import pytest


@pytest.fixture
def db(tmp_path, monkeypatch):
    """테스트마다 독립된 임시 SQLite DB"""
    import db.database as dbmod
    monkeypatch.setattr(dbmod, "DB_PATH", str(tmp_path / "test.db"))
    dbmod.init_db()
    return str(tmp_path / "test.db")
