import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, update
from sqlalchemy.orm import Session

from app import auth
from app.main import app
from app.models import AuthSession, Note
from test_auth import ORIGIN, provider, signed_in
from test_database import migrated_engine


@pytest.fixture
def notes_site(tmp_path, monkeypatch):
    engine, config = migrated_engine(tmp_path, monkeypatch)
    monkeypatch.setenv("APP_ORIGIN", ORIGIN)
    monkeypatch.setenv("COMPASS_GITHUB_CLIENT_ID", "fixture-id")
    monkeypatch.setenv("COMPASS_GITHUB_CLIENT_SECRET", "fixture-secret")
    from app import main
    from app.database import get_session

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = session
    monkeypatch.setattr(main, "SessionLocal", lambda: Session(engine))
    try:
        yield engine, config, monkeypatch
    finally:
        app.dependency_overrides.pop(get_session)
        engine.dispose()


def client():
    return TestClient(app, base_url=ORIGIN, follow_redirects=False)


def token_headers(browser):
    return {"X-CSRF-Token": browser.get("/api/auth/csrf").json()["token"]}


def test_crud_persistence_and_private_cache(notes_site):
    engine, _, monkeypatch = notes_site
    provider(monkeypatch)
    with client() as browser:
        signed_in(browser)
        headers = token_headers(browser)
        created = browser.post("/api/notes", json={"title": "  First  ", "content": "plain <script>text</script>"}, headers=headers)
        assert created.status_code == 201
        assert created.headers["cache-control"] == "no-store"
        note = created.json()["note"]
        assert set(note) == {"id", "title", "content", "created_at", "updated_at"}
        assert note["title"] == "First"
        assert "owner_user_id" not in note
        assert browser.get("/api/notes").json() == {"notes": [note]}
        with Session(engine) as db:
            persisted = db.scalar(select(Note).where(Note.id == note["id"]))
            assert persisted.content == note["content"]
        updated = browser.patch(f"/api/notes/{note['id']}", json={"content": "changed"}, headers=headers)
        assert updated.status_code == 200
        assert updated.json()["note"]["content"] == "changed"
        assert browser.get("/api/notes").json()["notes"][0]["content"] == "changed"
        assert browser.delete(f"/api/notes/{note['id']}", headers=headers).status_code == 204
        assert browser.get("/api/notes").json() == {"notes": []}
        assert browser.delete(f"/api/notes/{note['id']}", headers=headers).status_code == 404


def test_auth_csrf_isolation_and_revocation(notes_site):
    engine, _, monkeypatch = notes_site
    with client() as first, client() as second:
        for method, path in (("get", "/api/notes"), ("post", "/api/notes"),
                             ("patch", "/api/notes/1"), ("delete", "/api/notes/1")):
            assert getattr(first, method)(path).status_code == 401
        provider(monkeypatch, {"id": 1, "login": "one", "avatar_url": None})
        first_cookie = signed_in(first)
        first_headers = token_headers(first)
        data = {"title": "Secret", "content": "owner one"}
        assert first.post("/api/notes", json=data).status_code == 403
        assert first.post("/api/notes", json=data, headers={"X-CSRF-Token": "invalid"}).status_code == 403
        created = first.post("/api/notes", json=data, headers=first_headers).json()["note"]
        note_path = f"/api/notes/{created['id']}"
        provider(monkeypatch, {"id": 2, "login": "two", "avatar_url": None})
        signed_in(second)
        second_headers = token_headers(second)
        assert second.post("/api/notes", json=data, headers=first_headers).status_code == 403
        assert first.post("/api/notes", json=data, headers=second_headers).status_code == 403
        assert second.post("/api/notes", json=data, headers={**second_headers, "Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert second.post("/api/notes", json={**data, "owner_user_id": 1}, headers=second_headers).status_code == 422
        second_note = second.post("/api/notes", json=data, headers=second_headers)
        assert second_note.status_code == 201
        second_id = second_note.json()["note"]["id"]
        assert second_id != created["id"]
        assert second.get("/api/notes").json() == {"notes": [second_note.json()["note"]]}
        assert second.patch(note_path, json={"title": "stolen"}, headers=second_headers).status_code == 404
        assert second.delete(note_path, headers=second_headers).status_code == 404
        assert first.patch(f"/api/notes/{second_id}", json={"title": "stolen"}, headers=first_headers).status_code == 404
        assert first.delete(f"/api/notes/{second_id}", headers=first_headers).status_code == 404
        assert first.get("/api/notes").json()["notes"] == [created]
        with Session(engine) as db:
            db.execute(update(AuthSession).where(AuthSession.digest == auth.digest("session", first_cookie))
                       .values(expires_at=int(time.time()) - 1))
            db.commit()
        assert first.get("/api/notes").status_code == 401
        assert first.patch(note_path, json={"title": "expired"}, headers=first_headers).status_code == 401
        assert second.post("/api/auth/logout", headers=second_headers).status_code == 204
        assert second.get("/api/notes").status_code == 401
        assert second.delete(note_path, headers=second_headers).status_code == 401


@pytest.mark.parametrize("data", [
    {"title": " ", "content": "ok"}, {"title": "x" * 121, "content": "ok"},
    {"title": "ok", "content": "x" * 10001}, {"title": 7, "content": "ok"},
    {"title": "ok", "content": None}, {"title": "ok"},
])
def test_invalid_creation(notes_site, data):
    _, _, monkeypatch = notes_site
    provider(monkeypatch)
    with client() as browser:
        signed_in(browser)
        assert browser.post("/api/notes", json=data, headers=token_headers(browser)).status_code == 422
        assert browser.get("/api/notes").json() == {"notes": []}


def test_invalid_patch_and_migration(notes_site):
    engine, config, monkeypatch = notes_site
    from alembic import command
    assert "notes" in inspect(engine).get_table_names()
    assert "ix_notes_owner_created" in {index["name"] for index in inspect(engine).get_indexes("notes")}
    provider(monkeypatch)
    with client() as browser:
        signed_in(browser)
        headers = token_headers(browser)
        note = browser.post("/api/notes", json={"title": "ok", "content": ""}, headers=headers).json()["note"]
        for data in ({}, {"title": "  "}, {"title": None}, {"content": None}, {"content": "x" * 10001}):
            assert browser.patch(f"/api/notes/{note['id']}", json=data, headers=headers).status_code == 422
        assert browser.get("/api/notes").json()["notes"] == [note]
    command.check(config)
    command.downgrade(config, "01c_csrf")
    assert "notes" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    assert "notes" in inspect(engine).get_table_names()
