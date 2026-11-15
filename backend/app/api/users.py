import asyncio
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user_id, get_db
from app.models.enums import PlanType
from app.models.folder import Folder
from app.models.user import User
from app.models.user_folder import UserFolder
from app.services import r2

router = APIRouter(prefix="/api/users", tags=["users"])


class UserMeResponse(BaseModel):
    id: str
    email: str
    name: str
    plan: PlanType
    pro_renews_at: datetime | None = None   # next billing date (active Pro)
    pro_expires_at: datetime | None = None  # Pro access end date (canceled, grace period)

    model_config = {"from_attributes": True}


@router.get("/me", response_model=UserMeResponse)
async def get_me(
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if user_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    user = await db.get(User, uuid.UUID(user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserMeResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        plan=user.plan,
        pro_renews_at=user.pro_renews_at,
        pro_expires_at=user.pro_expires_at,
    )


@router.delete("/me", status_code=204)
async def delete_account(
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if user_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")

    user_uuid = uuid.UUID(user_id)

    user = await db.get(User, user_uuid)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.lemonsqueezy_subscription_id or user.stripe_subscription_id:
        raise HTTPException(
            status_code=409,
            detail="Cancel your subscription before deleting your account.",
        )

    # Fetch all folders linked to this user
    uf_result = await db.execute(
        select(UserFolder).where(UserFolder.user_id == user_uuid)
    )
    user_folders = uf_result.scalars().all()

    for uf in user_folders:
        folder = await db.get(Folder, uf.folder_id)
        await db.delete(uf)

        if folder is None:
            continue

        # Count remaining links after removing this user's entry
        remaining_result = await db.execute(
            select(func.count(UserFolder.id)).where(
                UserFolder.folder_id == folder.id,
                UserFolder.user_id != user_uuid,
            )
        )
        remaining = remaining_result.scalar()

        # Only fully delete folders owned by this user with no remaining links
        if remaining == 0 and folder.user_id == user_uuid:
            try:
                await asyncio.to_thread(r2.delete_folder_images, str(folder.id))
            except Exception:
                pass
            await db.delete(folder)  # CASCADE deletes ImageEmbedding rows

    # Delete the user record
    await db.delete(user)

    await db.commit()
