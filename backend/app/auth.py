"""Browser-bound OAuth attempts, opaque sessions and CSRF-protected writes."""

import base64
import hashlib
import os
import re
import secrets
import time
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from .database import get_session
from .github import ProviderError, fetch_profile
from .models import AuthSession, LoginState, User, utc_now

router = APIRouter(prefix="/api/auth")
SESSION = "__Host-compass-session"
VERIFIER = "__Host-compass-verifier"
COOKIE = dict(secure=True, httponly=True, samesite="lax", path="/")
ATTEMPT_TTL = 600
SESSION_TTL = 7 * 86400
CALLBACK = "/api/auth/github/callback"


def public_origin():
    value = os.getenv("APP_ORIGIN", "")
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    match = re.fullmatch(rf"https://({label}(?:\.{label})*)(?::([1-9][0-9]{{0,4}}))?", value)
    if not match or len(match[1]) > 253:
        return None
    if match[2] and (int(match[2]) > 65535 or match[2] == "443"):
        return None
    return value


def configuration():
    origin = public_origin()
    client, secret = os.getenv("COMPASS_GITHUB_CLIENT_ID"), os.getenv("COMPASS_GITHUB_CLIENT_SECRET")
    if origin and client and secret:
        return client, secret, origin + CALLBACK
    return None


def digest(namespace, value):
    return hashlib.sha256(f"{namespace}:{value}".encode()).hexdigest()


def user_insert(dialect_name):
    return (postgres_insert if dialect_name == "postgresql" else sqlite_insert)(User)


def valid_nonce(value):
    return bool(value and re.fullmatch(r"[A-Za-z0-9_-]{43}", value))


def outcome(error=None):
    return RedirectResponse("/" if error is None else f"/?auth_error={error}", status_code=303)


@router.get("/github/login")
def login(db: Session = Depends(get_session)):
    config = configuration()
    if not config:
        return outcome("unavailable")
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute(delete(LoginState).where(LoginState.expires_at <= now))
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    db.add(LoginState(digest=digest(state, verifier), expires_at=now + ATTEMPT_TTL))
    db.commit()
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query = urlencode(dict(client_id=config[0], redirect_uri=config[2], state=state, scope="",
                           code_challenge=challenge, code_challenge_method="S256"))
    response = RedirectResponse(f"https://github.com/login/oauth/authorize?{query}", status_code=303)
    response.set_cookie(VERIFIER, verifier, max_age=ATTEMPT_TTL, **COOKIE)
    return response


@router.get("/github/callback")
async def callback(request: Request, db: Session = Depends(get_session)):
    config = configuration()
    state = request.query_params.get("state")
    verifier = request.cookies.get(VERIFIER)
    if len(request.query_params.getlist("state")) != 1:
        return outcome("invalid")
    if not config or not valid_nonce(state) or not valid_nonce(verifier):
        return outcome("invalid")
    consumed = db.execute(delete(LoginState).where(
        LoginState.digest == digest(state, verifier), LoginState.expires_at > int(time.time())
    )).rowcount
    db.commit()
    if not consumed:
        return outcome("invalid")

    code = request.query_params.get("code")
    if "error" in request.query_params:
        response = outcome("denied" if request.query_params["error"] == "access_denied" else "failed")
    elif len(request.query_params.getlist("code")) != 1 or not code or len(code) > 1024:
        response = outcome("invalid")
    else:
        try:
            profile = await fetch_profile(*config, code, verifier)
        except ProviderError:
            response = outcome("failed")
        else:
            statement = user_insert(db.bind.dialect.name).values(**profile)
            user_id = db.scalar(statement.on_conflict_do_update(
                index_elements=[User.github_user_id],
                set_=dict(github_username=profile["github_username"], avatar_url=profile["avatar_url"],
                          updated_at=utc_now()),
            ).returning(User.id))
            previous = request.cookies.get(SESSION)
            if valid_nonce(previous):
                db.execute(delete(AuthSession).where(AuthSession.digest == digest("session", previous)))
            identifier = secrets.token_urlsafe(32)
            db.add(AuthSession(digest=digest("session", identifier), user_id=user_id,
                               csrf_token=secrets.token_urlsafe(32),
                               expires_at=int(time.time()) + SESSION_TTL))
            db.commit()
            response = outcome()
            response.set_cookie(SESSION, identifier, max_age=SESSION_TTL, **COOKIE)
    response.delete_cookie(VERIFIER, **COOKIE)
    return response


def current_session(request: Request, db: Session = Depends(get_session)):
    identifier = request.cookies.get(SESSION)
    if valid_nonce(identifier):
        record = db.scalar(select(AuthSession).where(
            AuthSession.digest == digest("session", identifier), AuthSession.expires_at > int(time.time())))
        if record:
            return record
    raise HTTPException(401, "Sign in required")


@router.get("/me")
def me(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    user = db.get(User, record.user_id)
    return {"id": user.id, "username": user.github_username, "avatar_url": user.avatar_url}


@router.get("/csrf")
def csrf(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    if record.csrf_token is None:
        record.csrf_token = secrets.token_urlsafe(32)
        db.commit()
    return {"token": record.csrf_token}


def verify_mutation(request: Request, db: Session):
    """Central guard for every unsafe /api request, including future mutations."""
    record = current_session(request, db)
    supplied = request.headers.getlist("x-csrf-token")
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site == "cross-site":
        raise HTTPException(403, "Request verification failed")
    if len(supplied) != 1 or not valid_nonce(supplied[0]):
        raise HTTPException(403, "Request verification failed")
    if not record.csrf_token or not secrets.compare_digest(supplied[0], record.csrf_token):
        raise HTTPException(403, "Request verification failed")


@router.post("/logout", status_code=204)
def logout(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    db.execute(delete(AuthSession).where(AuthSession.digest == record.digest))
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION, **COOKIE)
    return response
