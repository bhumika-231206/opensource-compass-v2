import time

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, update
from sqlalchemy.orm import Session

from app import auth
from app.main import app
from app.models import AuthSession, Bookmark, Contribution, ContributionEvent, Preference
from test_auth import ORIGIN, provider, signed_in
from test_notes import notes_site, token_headers

BASE = "/api/workspace"
ISSUE = {"github_issue_id": 73123, "repository": "owner/project", "issue_number": 42,
         "title": "Repair the parser", "url": "https://github.com/owner/project/issues/42"}


def client():
    return TestClient(app, base_url=ORIGIN, follow_redirects=False)


def test_bookmarks_contributions_dashboard_and_persistence(notes_site):
    engine, _, monkeypatch = notes_site
    provider(monkeypatch)
    with client() as browser:
        signed_in(browser)
        headers = token_headers(browser)
        bookmark = browser.post(BASE + "/bookmarks", json=ISSUE, headers=headers)
        assert bookmark.status_code == 201 and bookmark.headers["cache-control"] == "no-store"
        saved = bookmark.json()["bookmark"]
        assert saved["created_at"] and saved["notes"] == ""
        assert browser.post(BASE + "/bookmarks", json=ISSUE, headers=headers).status_code == 409
        assert browser.post(BASE + "/bookmarks", json={**ISSUE, "github_issue_id": 73124}, headers=headers).status_code == 409
        changed = browser.patch(BASE + f"/bookmarks/{saved['id']}", json={"notes": "Read tests first"}, headers=headers)
        assert changed.json()["bookmark"]["notes"] == "Read tests first"
        created = browser.post(BASE + "/contributions", json=ISSUE, headers=headers)
        assert created.status_code == 201
        item = created.json()["contribution"]
        assert item["status"] == "interested" and item["verification"] == "manual"
        assert browser.post(BASE + "/contributions", json=ISSUE, headers=headers).status_code == 409
        assert browser.post(BASE + "/contributions", json={**ISSUE, "github_issue_id": 73124}, headers=headers).status_code == 409
        revised = browser.patch(BASE + f"/contributions/{item['id']}", json={"status": "pull_request_submitted",
            "notes": "Opened draft", "pull_request_url": "https://github.com/owner/project/pull/13"}, headers=headers)
        assert revised.status_code == 200 and revised.json()["contribution"]["notes"] == "Opened draft"
        assert browser.patch(BASE + f"/contributions/{item['id']}", json={"status": "completed"}, headers=headers).status_code == 200
        dashboard = browser.get(BASE + "/dashboard")
        assert dashboard.headers["cache-control"] == "no-store"
        assert {key: dashboard.json()[key] for key in ("total_bookmarks", "tracked_contributions", "active_contributions", "completed_contributions")} == {
            "total_bookmarks": 1, "tracked_contributions": 1, "active_contributions": 0, "completed_contributions": 1}
        assert dashboard.json()["status_distribution"]["completed"] == 1
        assert {event["action"] for event in dashboard.json()["recent_activity"]} >= {"bookmarked", "created", "updated"}
        assert dashboard.json()["verification"] == "manual"
        assert len(browser.get(BASE + "/contributions/history").json()["history"]) == 3
        with Session(engine) as db:
            assert db.scalar(select(Bookmark)).notes == "Read tests first"
            assert db.scalar(select(Contribution)).status == "completed"
        assert browser.delete(BASE + f"/contributions/{item['id']}", headers=headers).status_code == 204
        assert browser.get(BASE + "/dashboard").json()["tracked_contributions"] == 0
        assert len(browser.get(BASE + "/contributions/history").json()["history"]) == 4
        with Session(engine) as db:
            assert db.scalar(select(ContributionEvent).where(ContributionEvent.action == "deleted")).contribution_id is None
        assert browser.delete(BASE + f"/bookmarks/{saved['id']}", headers=headers).status_code == 204
        assert browser.get(BASE + "/bookmarks").json() == {"bookmarks": []}


def test_preferences_save_edit_reset_and_validation(notes_site):
    engine, _, monkeypatch = notes_site
    provider(monkeypatch)
    with client() as browser:
        signed_in(browser)
        headers = token_headers(browser)
        defaults = browser.get(BASE + "/preferences").json()["preferences"]
        assert defaults["languages"] == [] and defaults["updated_at"] is None
        data = {"languages": ["Python", "Rust"], "skills": ["Testing"], "experience_level": "beginner",
                "contribution_types": ["bugs", "documentation"], "beginner_friendly": True, "unassigned_only": True}
        assert browser.put(BASE + "/preferences", json=data, headers=headers).status_code == 200
        assert browser.get(BASE + "/preferences").json()["preferences"]["languages"] == ["Python", "Rust"]
        with Session(engine) as db:
            assert db.scalar(select(Preference)).beginner_friendly is True
        assert browser.put(BASE + "/preferences", json={**data, "skills": ["Docs"]}, headers=headers).status_code == 200
        for invalid in ({**data, "languages": ["Python", "python"]}, {**data, "skills": ["x" * 51]},
                        {**data, "experience_level": "expert"}, {**data, "contribution_types": ["unknown"]},
                        {**data, "owner_user_id": 999}):
            assert browser.put(BASE + "/preferences", json=invalid, headers=headers).status_code == 422
        assert browser.delete(BASE + "/preferences", headers=headers).status_code == 204
        assert browser.get(BASE + "/preferences").json()["preferences"] == defaults


def test_auth_csrf_owner_isolation_and_invalid_inputs(notes_site):
    engine, _, monkeypatch = notes_site
    with client() as first, client() as second:
        for path in ("/bookmarks", "/contributions", "/contributions/history", "/dashboard", "/preferences"):
            assert first.get(BASE + path).status_code == 401
        for method, path in (("post", "/bookmarks"), ("patch", "/bookmarks/1"), ("delete", "/bookmarks/1"),
                             ("post", "/contributions"), ("patch", "/contributions/1"), ("delete", "/contributions/1"),
                             ("put", "/preferences"), ("delete", "/preferences")):
            assert getattr(first, method)(BASE + path).status_code == 401
        provider(monkeypatch, {"id": 1, "login": "first", "avatar_url": None})
        cookie = signed_in(first)
        first_headers = token_headers(first)
        assert first.post(BASE + "/bookmarks", json=ISSUE).status_code == 403
        assert first.post(BASE + "/bookmarks", json=ISSUE, headers={"X-CSRF-Token": "bad"}).status_code == 403
        bookmark = first.post(BASE + "/bookmarks", json=ISSUE, headers=first_headers).json()["bookmark"]
        contribution = first.post(BASE + "/contributions", json=ISSUE, headers=first_headers).json()["contribution"]
        provider(monkeypatch, {"id": 2, "login": "second", "avatar_url": None})
        signed_in(second)
        second_headers = token_headers(second)
        assert second.get(BASE + "/bookmarks").json() == {"bookmarks": []}
        assert second.get(BASE + "/contributions").json() == {"contributions": []}
        assert second.get(BASE + "/dashboard").json()["total_bookmarks"] == 0
        assert second.get(BASE + "/contributions/history").json()["history"] == []
        assert second.patch(BASE + f"/bookmarks/{bookmark['id']}", json={"notes": "stolen"}, headers=second_headers).status_code == 404
        assert second.delete(BASE + f"/bookmarks/{bookmark['id']}", headers=second_headers).status_code == 404
        assert second.patch(BASE + f"/contributions/{contribution['id']}", json={"status": "completed"}, headers=second_headers).status_code == 404
        assert second.delete(BASE + f"/contributions/{contribution['id']}", headers=second_headers).status_code == 404
        assert second.post(BASE + "/bookmarks", json=ISSUE, headers=second_headers).status_code == 201
        assert second.post(BASE + "/contributions", json=ISSUE, headers=second_headers).status_code == 201
        assert second.post(BASE + "/bookmarks", json=ISSUE, headers=first_headers).status_code == 403
        assert first.post(BASE + "/bookmarks", json=ISSUE, headers={**first_headers, "Sec-Fetch-Site": "cross-site"}).status_code == 403
        for invalid in ({**ISSUE, "url": "https://evil.example/owner/project/issues/42"},
                        {**ISSUE, "url": "https://github.com/owner/project/issues/43"},
                        {**ISSUE, "github_issue_id": 0}, {**ISSUE, "owner_user_id": 2},
                        {**ISSUE, "title": " "}):
            assert first.post(BASE + "/bookmarks", json=invalid, headers=first_headers).status_code == 422
        for invalid in ({**ISSUE, "status": "merged"}, {**ISSUE, "pull_request_url": "https://evil.example/pull/1"},
                        {**ISSUE, "notes": "x" * 10001}):
            assert first.post(BASE + "/contributions", json=invalid, headers=first_headers).status_code == 422
        for invalid in ({}, {"status": "merged"}, {"notes": None}, {"pull_request_url": "https://github.com/owner/project/issues/42"}):
            assert first.patch(BASE + f"/contributions/{contribution['id']}", json=invalid, headers=first_headers).status_code == 422
        with Session(engine) as db:
            db.execute(update(AuthSession).where(AuthSession.digest == auth.digest("session", cookie)).values(expires_at=int(time.time()) - 1))
            db.commit()
        assert first.get(BASE + "/dashboard").status_code == 401
        assert first.patch(BASE + f"/contributions/{contribution['id']}", json={"status": "completed"}, headers=first_headers).status_code == 401
        assert second.post("/api/auth/logout", headers=second_headers).status_code == 204
        assert second.get(BASE + "/bookmarks").status_code == 401


def test_workspace_migration_constraints(notes_site):
    engine, config, _ = notes_site
    tables = set(inspect(engine).get_table_names())
    assert {"bookmarks", "contributions", "contribution_events", "preferences"} <= tables
    assert "uq_bookmarks_owner_issue" in {item["name"] for item in inspect(engine).get_unique_constraints("bookmarks")}
    assert "ix_contributions_owner_updated" in {item["name"] for item in inspect(engine).get_indexes("contributions")}
    command.check(config)
    command.downgrade(config, "01d_notes")
    assert "notes" in inspect(engine).get_table_names()
    assert "bookmarks" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    assert "bookmarks" in inspect(engine).get_table_names()
