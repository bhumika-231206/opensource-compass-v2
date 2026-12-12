import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql, sqlite

from app.auth import user_insert
from app.main import app
from app.models import User


@pytest.mark.parametrize("name,dialect", [("sqlite", sqlite.dialect()), ("postgresql", postgresql.dialect())])
def test_oauth_upsert_uses_database_dialect(name, dialect):
    statement = user_insert(name).values(github_user_id=1, github_username="example")
    sql = str(statement.on_conflict_do_update(index_elements=[User.github_user_id],
        set_={"github_username": "updated"}).returning(User.id).compile(dialect=dialect))
    assert "ON CONFLICT" in sql and "RETURNING" in sql


def test_production_rejects_missing_configuration(monkeypatch):
    monkeypatch.setenv("COMPASS_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "sqlite:////tmp/compass.db")
    monkeypatch.setenv("APP_ORIGIN", "http://example.com")
    monkeypatch.delenv("COMPASS_GITHUB_CLIENT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="Production requires"):
        with TestClient(app):
            pass
