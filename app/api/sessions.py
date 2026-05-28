from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user
from app.schemas.session import SessionCreateRequest, SessionDetail, SessionSummary
from app.services.chat_session_store import ChatSessionStore, get_chat_session_store

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _to_summary(session) -> SessionSummary:
    return SessionSummary(
        session_id=session.session_id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=len(session.messages),
    )


@router.post("", response_model=SessionDetail, status_code=status.HTTP_201_CREATED)
def create_session(
    _: Annotated[str, Depends(get_current_user)],
    store: Annotated[ChatSessionStore, Depends(get_chat_session_store)],
    body: SessionCreateRequest | None = None,
) -> SessionDetail:
    title = body.title if body is not None else None
    session = store.create_session(title=title)
    return SessionDetail(
        session_id=session.session_id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=session.messages,
    )


@router.get("", response_model=list[SessionSummary])
def list_sessions(
    _: Annotated[str, Depends(get_current_user)],
    store: Annotated[ChatSessionStore, Depends(get_chat_session_store)],
) -> list[SessionSummary]:
    return [_to_summary(s) for s in store.list_sessions()]


@router.get("/{session_id}", response_model=SessionDetail)
def get_session(
    _: Annotated[str, Depends(get_current_user)],
    session_id: str,
    store: Annotated[ChatSessionStore, Depends(get_chat_session_store)],
) -> SessionDetail:
    session = store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return SessionDetail(
        session_id=session.session_id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=session.messages,
    )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    _: Annotated[str, Depends(get_current_user)],
    session_id: str,
    store: Annotated[ChatSessionStore, Depends(get_chat_session_store)],
) -> None:
    if not store.delete_session(session_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
