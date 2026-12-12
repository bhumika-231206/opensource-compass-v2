import base64
import hashlib
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, update
from sqlalchemy.orm import Session

from app import auth, github, main
from app.database import get_session
from app.main import app
from app.models import AuthSession, LoginState, User
from test_database import migrated_engine

ORIGIN = "https://compass.example"
AUTH = "/api/auth"
PROFILE = {"id": 314, "login": "fixture", "avatar_url": "https://avatars.githubusercontent.com/u/314"}
ORIGINAL_ASYNC_CLIENT = httpx.AsyncClient


@pytest.fixture
def site(tmp_path, monkeypatch):
    engine, _ = migrated_engine(tmp_path, monkeypatch)
    monkeypatch.setenv("APP_ORIGIN", ORIGIN)
    monkeypatch.setenv("COMPASS_GITHUB_CLIENT_ID", "fixture-id")
    monkeypatch.setenv("COMPASS_GITHUB_CLIENT_SECRET", "fixture-secret")

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = session
    monkeypatch.setattr(main, "SessionLocal", lambda: Session(engine))
    try:
        with TestClient(app, base_url=ORIGIN, follow_redirects=False) as client:
            yield client, engine
    finally:
        app.dependency_overrides.pop(get_session)
        engine.dispose()


def provider(monkeypatch, profile=PROFILE, failure=None):
    import json
    client_class = ORIGINAL_ASYNC_CLIENT
    calls = []

    def handle(request):
        calls.append(request)
        token = request.url.host == "github.com"
        if failure == "network":
            raise httpx.ConnectError("unavailable")
        if failure == "timeout":
            raise httpx.ReadTimeout("timeout")
        status = 302 if failure == "redirect" else 200
        result = {"access_token": "fixture-access", "token_type": "bearer", "scope": ""} if token else profile
        if token and failure == "denied_token":
            result = {"error": "bad_verification_code"}
        if token and failure == "scope":
            result["scope"] = "repo"
        body = json.dumps(result).encode()
        if failure == "malformed":
            body = b"["
        if failure == "oversize":
            body = b" " * 65537
        return httpx.Response(status, stream=httpx.ByteStream(body))

    monkeypatch.setattr(github.httpx, "AsyncClient", lambda **kw: client_class(transport=httpx.MockTransport(handle), **kw))
    return calls


def begin(client):
    response = client.get(AUTH + "/github/login", params={"next": "https://elsewhere.example"})
    assert response.status_code == 303
    location = urlsplit(response.headers["location"])
    assert (location.scheme, location.netloc, location.path) == ("https", "github.com", "/login/oauth/authorize")
    query = parse_qs(location.query, keep_blank_values=True)
    assert query["redirect_uri"] == [ORIGIN + auth.CALLBACK]
    assert query["scope"] == [""]
    verifier = client.cookies[auth.VERIFIER]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    assert query["code_challenge_method"] == ["S256"] and query["code_challenge"] == [challenge]
    secure_cookie(response.headers["set-cookie"])
    return query["state"][0], verifier


def secure_cookie(header):
    assert all(key in header.lower() for key in ["secure", "httponly", "samesite=lax", "path=/", "max-age="])
    assert "domain=" not in header.lower()


def complete(client, state, **params):
    return client.get(auth.CALLBACK, params={"state": state, **params})


def signed_in(client):
    state, _ = begin(client)
    response = complete(client, state, code="fixture-code")
    assert response.status_code == 303 and response.headers["location"] == "/"
    assert response.headers["referrer-policy"] == "no-referrer"
    secure_cookie(response.headers.get_list("set-cookie")[0])
    return client.cookies[auth.SESSION]


def test_login_update_rotation_and_logout(site, monkeypatch):
    client, engine = site
    profile = PROFILE.copy()
    calls = provider(monkeypatch, profile)
    for path in ("/me", "/csrf"):
        response = client.get(AUTH + path)
        assert response.status_code == 401 and response.headers["cache-control"] == "no-store"
    state, verifier = begin(client)
    response = complete(client, state, code="fixture-code")
    assert response.headers["location"] == "/"
    assert auth.VERIFIER not in client.cookies
    old = client.cookies[auth.SESSION]
    assert parse_qs(calls[0].content.decode())["code_verifier"] == [verifier]
    assert calls[1].headers["authorization"] == "Bearer fixture-access"
    first = client.get(AUTH + "/csrf")
    assert first.headers["cache-control"] == "no-store"
    assert client.get(AUTH + "/me").json() == {"id": 1, "username": "fixture", "avatar_url": PROFILE["avatar_url"]}
    profile["login"] = "renamed"
    current = signed_in(client)
    assert current != old
    with Session(engine) as db:
        assert db.scalars(select(User)).one().github_username == "renamed"
        assert db.scalars(select(AuthSession)).one().digest == auth.digest("session", current)
    csrf = client.get(AUTH + "/csrf").json()["token"]
    for origin, token in [(ORIGIN, ""), (ORIGIN, "invalid"), (ORIGIN, first.json()["token"])]:
        headers = {"Origin": origin} if origin else {}
        if token:
            headers["X-CSRF-Token"] = token
        headers["X-Forwarded-Host"] = "compass.example"
        assert client.post(AUTH + "/logout", headers=headers).status_code == 403
    headers = {"Origin": ORIGIN, "X-CSRF-Token": csrf}
    assert client.post(AUTH + "/logout", headers={**headers, "Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post(AUTH + "/logout", headers={"Origin": "https://attacker.example"}).status_code == 403
    assert client.post(AUTH + "/logout", headers={"Origin": "null"}).status_code == 403
    assert client.get(AUTH + "/me").json()["username"] == "renamed"
    result = client.post(AUTH + "/logout", headers=headers)
    assert result.status_code == 204 and not result.content and auth.SESSION not in client.cookies
    for replay in (old, current):
        assert client.get(AUTH + "/me", headers={"cookie": f"{auth.SESSION}={replay}"}).status_code == 401
    assert client.post(AUTH + "/logout", headers=headers).status_code == 401


def test_state_binding_expiry_denial_and_replay(site, monkeypatch):
    client, engine = site
    calls = provider(monkeypatch)
    state, verifier = begin(client)
    client.cookies.clear()
    assert complete(client, state, code="x").headers["location"] == "/?auth_error=invalid"
    client.cookies.set(auth.VERIFIER, "a" * 43, domain="compass.example")
    assert complete(client, state, code="x").headers["location"] == "/?auth_error=invalid"
    client.cookies.set(auth.VERIFIER, verifier, domain="compass.example")
    assert complete(client, "b" * 43, code="x").headers["location"] == "/?auth_error=invalid"
    with Session(engine) as db:
        db.execute(update(LoginState).values(expires_at=int(time.time())))
        db.commit()
    assert complete(client, state, code="x").headers["location"] == "/?auth_error=invalid"
    state, verifier = begin(client)
    assert complete(client, state, error="access_denied").headers["location"] == "/?auth_error=denied"
    client.cookies.set(auth.VERIFIER, verifier, domain="compass.example")
    assert complete(client, state, code="x").headers["location"] == "/?auth_error=invalid"
    assert complete(client, begin(client)[0]).headers["location"] == "/?auth_error=invalid"
    assert calls == []


@pytest.mark.parametrize("failure", ["network", "timeout", "redirect", "malformed", "oversize", "denied_token", "scope", "bad_id"])
def test_provider_failure(site, monkeypatch, failure):
    client, _ = site
    provider(monkeypatch, {**PROFILE, "id": True}, failure)
    response = complete(client, begin(client)[0], code="private-code")
    assert response.headers["location"] == "/?auth_error=failed"
    assert auth.SESSION not in client.cookies


def test_expired_session(site, monkeypatch):
    client, engine = site
    provider(monkeypatch)
    signed_in(client)
    token = client.get(AUTH + "/csrf").json()["token"]
    with Session(engine) as db:
        db.execute(update(AuthSession).values(expires_at=int(time.time())))
        db.commit()
    for path in ("/me", "/csrf"):
        assert client.get(AUTH + path).status_code == 401
    assert client.post(AUTH + "/logout", headers={"Origin": ORIGIN, "X-CSRF-Token": token}).status_code == 401


@pytest.mark.parametrize("origin", ["http://localhost", "https://host.example/path", "https://a@b", "https://host:99999", ""])
def test_invalid_configuration_and_no_cors(site, monkeypatch, origin):
    client, _ = site
    monkeypatch.setenv("APP_ORIGIN", origin)
    assert client.get(AUTH + "/github/login").headers["location"] == "/?auth_error=unavailable"
    monkeypatch.setenv("APP_ORIGIN", ORIGIN)
    monkeypatch.delenv("COMPASS_GITHUB_CLIENT_SECRET")
    assert client.get(AUTH + "/github/login").headers["location"] == "/?auth_error=unavailable"
    assert client.get("/api/ready").status_code == 200
    result = client.options(AUTH + "/logout", headers={"Origin": "https://elsewhere.example",
                            "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in result.headers


def test_upgrade_preserves_checkpoint_user(tmp_path, monkeypatch):
    engine, config = migrated_engine(tmp_path, monkeypatch)
    command.downgrade(config, "01a_users")
    with Session(engine) as db:
        db.add(User(github_user_id=321, github_username="checkpoint"))
        db.commit()
    command.upgrade(config, "head")
    assert {"auth_sessions", "oauth_states"} <= set(inspect(engine).get_table_names())
    command.downgrade(config, "01a_users")
    with Session(engine) as db:
        assert db.scalar(select(User.github_username)) == "checkpoint"
    engine.dispose()

def test_two_active_sessions_cannot_share_csrf(site, monkeypatch):
    first, _ = site
    provider(monkeypatch)
    signed_in(first)
    with TestClient(app, base_url=ORIGIN, follow_redirects=False) as second:
        signed_in(second)
        headers = {"Origin": ORIGIN, "X-CSRF-Token": first.get(AUTH + "/csrf").json()["token"]}
        assert second.post(AUTH + "/logout", headers=headers).status_code == 403
        assert second.get(AUTH + "/me").status_code == first.get(AUTH + "/me").status_code == 200


def test_account_isolation_and_central_guard(site, monkeypatch):
    first, engine = site
    provider(monkeypatch)
    first_cookie = signed_in(first)
    first_token = first.get(AUTH + "/csrf").json()["token"]
    # GitHub usernames can be renamed or reused; identity must use the stable account ID.
    provider(monkeypatch, {**PROFILE, "id": 999, "login": "fixture"})
    with TestClient(app, base_url=ORIGIN, follow_redirects=False) as second:
        second_cookie = signed_in(second)
        second_token = second.get(AUTH + "/csrf").json()["token"]
        assert second.get(AUTH + "/me").json()["username"] == "fixture"
        assert second.get(AUTH + "/me").json()["id"] != first.get(AUTH + "/me").json()["id"]
        assert second.post(AUTH + "/logout", headers={"X-CSRF-Token": first_token}).status_code == 403
        assert first.post(AUTH + "/logout", headers={"X-CSRF-Token": second_token}).status_code == 403
        assert second.post("/api/future-mutation").status_code == 403
        assert second.post("/api/future-mutation", headers={"X-CSRF-Token": second_token}).status_code == 404
        assert second.post(AUTH + "/logout", headers={"Origin": "https://attacker.example", "Sec-Fetch-Site": "cross-site", "X-CSRF-Token": second_token}).status_code == 403
        assert first.get(AUTH + "/me").json()["username"] == "fixture"
        assert second.post(AUTH + "/logout", headers={"X-CSRF-Token": second_token}).status_code == 204
        assert first.get(AUTH + "/me").status_code == 200
        with Session(engine) as db:
            assert db.get(AuthSession, auth.digest("session", second_cookie)) is None
            assert db.get(AuthSession, auth.digest("session", first_cookie)) is not None


def test_token_endpoint_is_private_uncached_and_has_no_cors(site, monkeypatch):
    client, _ = site
    provider(monkeypatch)
    signed_in(client)
    response = client.get(AUTH + "/csrf", headers={"Origin": "https://attacker.example"})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"].startswith("application/json")
    assert "access-control-allow-origin" not in response.headers
    preflight = client.options(AUTH + "/logout", headers={
        "Origin": "https://attacker.example", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "X-CSRF-Token"})
    assert "access-control-allow-origin" not in preflight.headers
    client.cookies.clear()
    assert client.get(AUTH + "/csrf").status_code == 401


def test_session_token_survives_rewritten_origin(site, monkeypatch):
    client, engine = site
    provider(monkeypatch)
    identifier = signed_in(client)
    token = client.get(AUTH + "/csrf").json()["token"]
    forwarded = "https://compass-8765.app.github.dev"
    monkeypatch.setenv("APP_ORIGIN", forwarded)
    headers = {"Host": "compass-8765.app.github.dev", "Origin": "http://localhost:8765",
               "Sec-Fetch-Site": "same-origin", "X-CSRF-Token": token}
    for changed in ({"X-CSRF-Token": "invalid"}, {"Sec-Fetch-Site": "cross-site"}):
        assert client.post(AUTH + "/logout", headers={**headers, **changed}).status_code == 403
    result = client.post(AUTH + "/logout", headers=headers)
    assert result.status_code == 204 and auth.SESSION not in client.cookies
    with Session(engine) as db:
        assert db.get(AuthSession, auth.digest("session", identifier)) is None
    assert client.get(AUTH + "/me", headers={"cookie": f"{auth.SESSION}={identifier}"}).status_code == 401
