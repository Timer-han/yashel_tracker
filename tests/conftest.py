import pytest

from app.core.database.connection import db_manager


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Redirects the shared db_manager singleton at a throwaway SQLite file for one test."""
    db_path = str(tmp_path / "test.db")
    monkeypatch.setattr(db_manager, "db_path", db_path)
    return db_path
