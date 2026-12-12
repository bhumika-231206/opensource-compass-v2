"""Private bookmarks, manual contribution tracking, dashboard and preferences."""

import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from .auth import current_session
from .database import get_session
from .models import (AuthSession, Bookmark, Contribution, ContributionEvent,
                     Preference, CONTRIBUTION_STATUSES, utc_now)

router = APIRouter(prefix="/api/workspace", tags=["workspace"])
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
TYPES = {"bugs", "documentation", "features", "testing", "accessibility", "performance"}


def timestamp(value: datetime) -> str:
    return value.replace(tzinfo=value.tzinfo or timezone.utc).isoformat()


def issue_url(value: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ValueError("Use a canonical GitHub issue URL")
    return value


def pr_url(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    parsed = urlsplit(value)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or parsed.query or parsed.fragment or not re.fullmatch(r"/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/pull/[1-9][0-9]*", parsed.path):
        raise ValueError("Use a GitHub pull request URL")
    return value


class IssueInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    github_issue_id: int = Field(gt=0)
    repository: str = Field(min_length=3, max_length=255)
    issue_number: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=300)
    url: str = Field(max_length=2048)

    @field_validator("repository")
    @classmethod
    def valid_repo(cls, value):
        if not REPO.fullmatch(value):
            raise ValueError("Use owner/repository")
        return value

    @field_validator("title")
    @classmethod
    def valid_title(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Title must not be blank")
        return value

    @field_validator("url")
    @classmethod
    def valid_url(cls, value):
        return issue_url(value)

    @model_validator(mode="after")
    def url_matches_issue(self):
        if urlsplit(self.url).path != f"/{self.repository}/issues/{self.issue_number}":
            raise ValueError("Issue URL must match repository and number")
        return self


class BookmarkInput(IssueInput):
    notes: str = Field(default="", max_length=10000)


class BookmarkPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notes: str = Field(max_length=10000)


class ContributionInput(IssueInput):
    status: str = "interested"
    notes: str = Field(default="", max_length=10000)
    pull_request_url: str | None = Field(default=None, max_length=2048)

    @field_validator("status")
    @classmethod
    def valid_status(cls, value):
        if value not in CONTRIBUTION_STATUSES:
            raise ValueError("Unknown contribution status")
        return value

    @field_validator("pull_request_url")
    @classmethod
    def valid_pr(cls, value):
        return pr_url(value)


class ContributionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str | None = None
    notes: str | None = Field(default=None, max_length=10000)
    pull_request_url: str | None = Field(default=None, max_length=2048)

    @field_validator("status")
    @classmethod
    def valid_status(cls, value):
        if value is None or value not in CONTRIBUTION_STATUSES:
            raise ValueError("Unknown contribution status")
        return value

    @field_validator("notes")
    @classmethod
    def valid_notes(cls, value):
        if value is None:
            raise ValueError("Notes must not be null")
        return value

    @field_validator("pull_request_url")
    @classmethod
    def valid_pr(cls, value):
        return pr_url(value)


class PreferencesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    languages: list[str] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=20)
    experience_level: str = "unspecified"
    contribution_types: list[str] = Field(default_factory=list, max_length=6)
    beginner_friendly: bool = False
    unassigned_only: bool = False

    @field_validator("languages", "skills")
    @classmethod
    def valid_labels(cls, value):
        cleaned = [item.strip() for item in value]
        if any(not item or len(item) > 50 for item in cleaned) or len({item.casefold() for item in cleaned}) != len(cleaned):
            raise ValueError("Use distinct labels of 1–50 characters")
        return cleaned

    @field_validator("experience_level")
    @classmethod
    def valid_level(cls, value):
        if value not in {"unspecified", "beginner", "intermediate", "advanced"}:
            raise ValueError("Unknown experience level")
        return value

    @field_validator("contribution_types")
    @classmethod
    def valid_types(cls, value):
        if len(set(value)) != len(value) or any(item not in TYPES for item in value):
            raise ValueError("Unknown or repeated contribution type")
        return value


def commit(db: Session):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This issue is already in your workspace") from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Could not save workspace change") from None


def owned(db, model, user_id, item_id):
    item = db.scalar(select(model).where(model.id == item_id, model.owner_user_id == user_id))
    if item is None:
        raise HTTPException(404, "Item not found")
    return item


def item_payload(item):
    result = {key: getattr(item, key) for key in ("id", "github_issue_id", "repository", "issue_number", "title", "url", "notes")}
    result.update(created_at=timestamp(item.created_at), updated_at=timestamp(item.updated_at))
    if isinstance(item, Contribution):
        result.update(status=item.status, pull_request_url=item.pull_request_url, verification="manual")
    return result


def event_payload(event):
    return {"id": event.id, "contribution_id": event.contribution_id, "github_issue_id": event.github_issue_id,
            "title": event.title, "action": event.action, "status": event.status, "created_at": timestamp(event.created_at)}


def record_event(db, item, action):
    db.add(ContributionEvent(owner_user_id=item.owner_user_id, contribution_id=item.id,
                             github_issue_id=item.github_issue_id, title=item.title, action=action, status=item.status))


@router.get("/bookmarks")
def bookmarks(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    rows = db.scalars(select(Bookmark).where(Bookmark.owner_user_id == record.user_id)
                      .order_by(Bookmark.created_at.desc(), Bookmark.id.desc())).all()
    return {"bookmarks": [item_payload(row) for row in rows]}


@router.post("/bookmarks", status_code=201)
def add_bookmark(data: BookmarkInput, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    item = Bookmark(owner_user_id=record.user_id, **data.model_dump())
    db.add(item)
    commit(db)
    db.refresh(item)
    return {"bookmark": item_payload(item)}


@router.patch("/bookmarks/{item_id}")
def edit_bookmark(item_id: int, data: BookmarkPatch, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    item = owned(db, Bookmark, record.user_id, item_id)
    item.notes = data.notes
    item.updated_at = utc_now()
    commit(db)
    db.refresh(item)
    return {"bookmark": item_payload(item)}


@router.delete("/bookmarks/{item_id}", status_code=204)
def remove_bookmark(item_id: int, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    db.delete(owned(db, Bookmark, record.user_id, item_id))
    commit(db)
    return Response(status_code=204)


@router.get("/contributions")
def contributions(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    rows = db.scalars(select(Contribution).where(Contribution.owner_user_id == record.user_id)
                      .order_by(Contribution.updated_at.desc(), Contribution.id.desc())).all()
    return {"contributions": [item_payload(row) for row in rows]}


@router.post("/contributions", status_code=201)
def add_contribution(data: ContributionInput, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    item = Contribution(owner_user_id=record.user_id, **data.model_dump())
    db.add(item)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This issue is already in your workspace") from None
    record_event(db, item, "created")
    commit(db)
    db.refresh(item)
    return {"contribution": item_payload(item)}


@router.patch("/contributions/{item_id}")
def edit_contribution(item_id: int, data: ContributionPatch, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Provide a change")
    item = owned(db, Contribution, record.user_id, item_id)
    for key, value in changes.items():
        setattr(item, key, value)
    item.updated_at = utc_now()
    record_event(db, item, "updated")
    commit(db)
    db.refresh(item)
    return {"contribution": item_payload(item)}


@router.delete("/contributions/{item_id}", status_code=204)
def remove_contribution(item_id: int, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    item = owned(db, Contribution, record.user_id, item_id)
    record_event(db, item, "deleted")
    db.flush()
    db.delete(item)
    commit(db)
    return Response(status_code=204)


@router.get("/contributions/history")
def history(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    rows = db.scalars(select(ContributionEvent).where(ContributionEvent.owner_user_id == record.user_id)
                      .order_by(ContributionEvent.created_at.desc(), ContributionEvent.id.desc()).limit(100)).all()
    return {"history": [event_payload(row) for row in rows]}


@router.get("/dashboard")
def dashboard(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    owner = record.user_id
    bookmarks_count = db.scalar(select(func.count()).select_from(Bookmark).where(Bookmark.owner_user_id == owner))
    counts = {status: count for status, count in db.execute(select(Contribution.status, func.count()).where(
        Contribution.owner_user_id == owner).group_by(Contribution.status))}
    events = db.scalars(select(ContributionEvent).where(ContributionEvent.owner_user_id == owner)
                        .order_by(ContributionEvent.created_at.desc(), ContributionEvent.id.desc()).limit(10)).all()
    recent_bookmarks = db.scalars(select(Bookmark).where(Bookmark.owner_user_id == owner)
                                  .order_by(Bookmark.created_at.desc(), Bookmark.id.desc()).limit(10)).all()
    activity = [event_payload(event) for event in events] + [
        {"id": f"bookmark-{item.id}", "contribution_id": None, "github_issue_id": item.github_issue_id,
         "title": item.title, "action": "bookmarked", "status": None, "created_at": timestamp(item.created_at)}
        for item in recent_bookmarks]
    activity.sort(key=lambda row: (row["created_at"], str(row["id"])), reverse=True)
    return {"total_bookmarks": bookmarks_count, "tracked_contributions": sum(counts.values()),
            "active_contributions": sum(count for status, count in counts.items() if status not in {"completed", "on_hold"}),
            "completed_contributions": counts.get("completed", 0),
            "status_distribution": {status: counts.get(status, 0) for status in CONTRIBUTION_STATUSES},
            "recent_activity": activity[:10],
            "verification": "manual"}


def preference_payload(item):
    if item is None:
        return PreferencesInput().model_dump() | {"updated_at": None}
    return {key: getattr(item, key) for key in PreferencesInput.model_fields} | {"updated_at": timestamp(item.updated_at)}


@router.get("/preferences")
def get_preferences(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    return {"preferences": preference_payload(db.get(Preference, record.user_id))}


@router.put("/preferences")
def save_preferences(data: PreferencesInput, record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    item = db.get(Preference, record.user_id)
    if item is None:
        item = Preference(owner_user_id=record.user_id, **data.model_dump())
        db.add(item)
    else:
        for key, value in data.model_dump().items():
            setattr(item, key, value)
        item.updated_at = utc_now()
    commit(db)
    db.refresh(item)
    return {"preferences": preference_payload(item)}


@router.delete("/preferences", status_code=204)
def reset_preferences(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    item = db.get(Preference, record.user_id)
    if item is not None:
        db.delete(item)
        commit(db)
    return Response(status_code=204)
