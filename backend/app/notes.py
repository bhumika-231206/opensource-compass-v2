"""Private notes owned by the current authenticated user."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .auth import current_session
from .database import get_session
from .models import AuthSession, Note, utc_now

router = APIRouter(prefix="/api/notes", tags=["notes"])


class NoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(max_length=10000)

    @field_validator("title")
    @classmethod
    def nonblank_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title must not be blank")
        return value


class NotePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=120)
    content: str | None = Field(default=None, max_length=10000)

    @field_validator("title")
    @classmethod
    def nonblank_title(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Title must not be null")
        value = value.strip()
        if not value:
            raise ValueError("Title must not be blank")
        return value

    @field_validator("content")
    @classmethod
    def content_not_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Content must not be null")
        return value


def payload(note: Note) -> dict:
    def timestamp(value: datetime) -> str:
        return value.replace(tzinfo=value.tzinfo or timezone.utc).isoformat()

    return {"id": note.id, "title": note.title, "content": note.content,
            "created_at": timestamp(note.created_at), "updated_at": timestamp(note.updated_at)}


def owned(db: Session, user_id: int, note_id: int) -> Note:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.owner_user_id == user_id))
    if note is None:
        raise HTTPException(404, "Note not found")
    return note


def commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(503, "Could not save note") from None


@router.get("")
def list_notes(record: AuthSession = Depends(current_session), db: Session = Depends(get_session)):
    notes = db.scalars(select(Note).where(Note.owner_user_id == record.user_id)
                       .order_by(Note.created_at.desc(), Note.id.desc())).all()
    return {"notes": [payload(note) for note in notes]}


@router.post("", status_code=201)
def create_note(data: NoteInput, record: AuthSession = Depends(current_session),
                db: Session = Depends(get_session)):
    note = Note(owner_user_id=record.user_id, title=data.title, content=data.content)
    db.add(note)
    commit(db)
    db.refresh(note)
    return {"note": payload(note)}


@router.patch("/{note_id}")
def update_note(note_id: int, data: NotePatch, record: AuthSession = Depends(current_session),
                db: Session = Depends(get_session)):
    note = owned(db, record.user_id, note_id)
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Provide a title or content")
    for key, value in changes.items():
        setattr(note, key, value)
    note.updated_at = utc_now()
    commit(db)
    db.refresh(note)
    return {"note": payload(note)}


@router.delete("/{note_id}", status_code=204)
def delete_note(note_id: int, record: AuthSession = Depends(current_session),
                db: Session = Depends(get_session)):
    note = owned(db, record.user_id, note_id)
    db.delete(note)
    commit(db)
    return Response(status_code=204)
