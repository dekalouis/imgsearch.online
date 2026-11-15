import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.chat import ChatMessage, ChatSession
from app.models.enums import MessageRole


async def get_or_create_session(
    db: AsyncSession, user_id: str, folder_id: str
) -> ChatSession:
    """Return the most recent session for user+folder, creating one if none exists."""
    result = await db.execute(
        select(ChatSession)
        .where(
            ChatSession.user_id == uuid.UUID(user_id),
            ChatSession.folder_id == uuid.UUID(folder_id),
        )
        .order_by(ChatSession.updated_at.desc())
        .limit(1)
    )
    session = result.scalar_one_or_none()
    if session is None:
        session = ChatSession(
            user_id=uuid.UUID(user_id),
            folder_id=uuid.UUID(folder_id),
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
    return session


async def get_session_with_messages(
    db: AsyncSession, session_id: str, user_id: str
) -> ChatSession | None:
    """Return session with eagerly loaded messages, verifying ownership."""
    result = await db.execute(
        select(ChatSession)
        .where(
            ChatSession.id == uuid.UUID(session_id),
            ChatSession.user_id == uuid.UUID(user_id),
        )
        .options(selectinload(ChatSession.messages))
    )
    return result.scalar_one_or_none()


async def add_message(
    db: AsyncSession,
    session_id: str,
    user_id: str,
    role: MessageRole,
    content: str,
) -> ChatMessage:
    """Add a message to the session and bump updated_at."""
    # Verify ownership
    result = await db.execute(
        select(ChatSession).where(
            ChatSession.id == uuid.UUID(session_id),
            ChatSession.user_id == uuid.UUID(user_id),
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise ValueError("Session not found")

    message = ChatMessage(
        session_id=uuid.UUID(session_id),
        role=role,
        content=content,
    )
    db.add(message)

    # Touch updated_at on the session
    session.updated_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(message)
    return message


async def clear_session(
    db: AsyncSession, session_id: str, user_id: str
) -> None:
    """Delete all messages for the session (ownership verified)."""
    result = await db.execute(
        select(ChatSession).where(
            ChatSession.id == uuid.UUID(session_id),
            ChatSession.user_id == uuid.UUID(user_id),
        )
    )
    if result.scalar_one_or_none() is None:
        raise ValueError("Session not found")

    await db.execute(
        delete(ChatMessage)
        .where(ChatMessage.session_id == uuid.UUID(session_id))
        .execution_options(synchronize_session=False)
    )
    await db.commit()
