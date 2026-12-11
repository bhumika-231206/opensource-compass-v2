import asyncio
from pathlib import Path

from httpx import ASGITransport, AsyncClient
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_session, make_engine

async def get(path):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get(path)


def test_health():
    response = asyncio.run(get("/api/health"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_info():
    response = asyncio.run(get("/api/info"))
    assert response.status_code == 200
    assert response.json() == {
        "name": "OpenSource Compass",
        "tagline": "Discover smarter. Contribute confidently.",
        "version": "0.1.0",
    }


def test_ready_success(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'ready.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "migrations"))
    command.upgrade(config, "head")
    engine = make_engine(url)
    factory = sessionmaker(bind=engine)
    async def isolated_session():
        with factory() as session:
            yield session
    app.dependency_overrides[get_session] = isolated_session
    try:
        response = asyncio.run(get("/api/ready"))
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_ready_failure_is_safe(tmp_path):
    url = f"sqlite:///{tmp_path / 'missing' / 'unavailable.db'}"
    engine = make_engine(url)
    factory = sessionmaker(bind=engine)
    async def isolated_session():
        with factory() as session:
            yield session
    app.dependency_overrides[get_session] = isolated_session
    try:
        response = asyncio.run(get("/api/ready"))
        assert response.status_code == 503
        assert response.json() == {"detail": "Database unavailable"}
        assert str(tmp_path) not in response.text
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
