import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user_id, get_db
from app.models.enums import MessageRole
from app.services import chat_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class ChatSessionRead(BaseModel):
    id: uuid.UUID
    folder_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatMessageRead(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: MessageRole
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatSessionWithMessages(ChatSessionRead):
    messages: list[ChatMessageRead]


class CreateSessionBody(BaseModel):
    folder_id: uuid.UUID


class AddMessageBody(BaseModel):
    role: MessageRole
    content: str = Field(min_length=1, max_length=20_000)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/sessions", response_model=ChatSessionRead)
async def get_or_create_session(
    body: CreateSessionBody,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    session = await chat_service.get_or_create_session(db, user_id, str(body.folder_id))
    return session


@router.get("/sessions/{session_id}", response_model=ChatSessionWithMessages)
async def get_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    session = await chat_service.get_session_with_messages(db, str(session_id), user_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.post("/sessions/{session_id}/messages", response_model=ChatMessageRead, status_code=201)
async def add_message(
    session_id: uuid.UUID,
    body: AddMessageBody,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        message = await chat_service.add_message(
            db, str(session_id), user_id, body.role, body.content
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Session not found")
    return message


@router.delete("/sessions/{session_id}/messages", status_code=204)
async def clear_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        await chat_service.clear_session(db, str(session_id), user_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Session not found")
