import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app import database
from app.database import make_engine
from app.models import User


def migrated_engine(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'isolated.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "migrations"))
    command.upgrade(config, "head")
    return make_engine(url), config


def test_connectivity_foreign_keys_and_session_lifecycle(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{tmp_path / 'connection.db'}")
    checkins = []
    from sqlalchemy import event
    event.listen(engine, "checkin", lambda connection, record: checkins.append(True))
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", factory)
    async def use_request_session():
        generator = database.get_session()
        session = await anext(generator)
        try:
            assert session.scalar(text("SELECT 1")) == 1
            assert session.scalar(text("PRAGMA foreign_keys")) == 1
        finally:
            await generator.aclose()
    asyncio.run(use_request_session())
    assert checkins == [True]
    engine.dispose()


def test_users_persist_and_github_id_is_unique(tmp_path, monkeypatch):
    engine, _ = migrated_engine(tmp_path, monkeypatch)
    factory = sessionmaker(bind=engine)
    with factory.begin() as session:
        session.add(User(github_user_id=12345, github_username="first-name"))
    with factory() as session:
        user = session.scalar(select(User).where(User.github_user_id == 12345))
        assert user.id is not None
        assert user.github_username == "first-name"
        assert user.created_at is not None
        assert user.updated_at is not None
    with pytest.raises(IntegrityError):
        with factory.begin() as session:
            session.add(User(github_user_id=12345, github_username="new-name"))
    with factory() as session:
        assert session.scalar(select(User).where(User.github_user_id == 12345)).github_username == "first-name"
    engine.dispose()


def test_migration_upgrade_repeat_and_downgrade_on_disposable_database(tmp_path, monkeypatch):
    engine, config = migrated_engine(tmp_path, monkeypatch)
    assert "users" in inspect(engine).get_table_names()
    assert {column["name"] for column in inspect(engine).get_columns("users")} == {
        "id", "github_user_id", "github_username", "display_name", "avatar_url", "created_at", "updated_at"
    }
    command.upgrade(config, "head")
    assert "users" in inspect(engine).get_table_names()
    command.check(config)
    command.downgrade(config, "base")
    assert "users" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    assert "users" in inspect(engine).get_table_names()
    engine.dispose()
