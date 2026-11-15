import asyncio
import logging
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)
from arq.connections import ArqRedis, create_pool
from arq.connections import RedisSettings
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.enums import FolderStatus, PlanType
from app.services import rate_limit
from app.models.folder import Folder
from app.models.image_embedding import ImageEmbedding
from app.models.user import User
from app.models.user_folder import UserFolder
from app.schemas.folder import AnonMutateRequest, FolderClaimRequest, FolderCreated, FolderRead, FolderStatusResponse
from app.services import drive, r2


# async def _get_google_token_for_user(db: AsyncSession, user_id: str) -> tuple[str | None, User | None]:
#     """Fetch the user's current Google OAuth token from Clerk. Returns (token, user)."""
#     result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
#     user = result.scalar_one_or_none()
#     if not user or not user.clerk_id:
#         return None, user
#     try:
#         async with httpx.AsyncClient(timeout=5.0) as client:
#             r = await client.get(
#                 f"{settings.CLERK_API_URL}/users/{user.clerk_id}/oauth_access_tokens/google",
#                 headers={"Authorization": f"Bearer {settings.CLERK_SECRET_KEY}"},
#             )
#         logger.debug("Clerk oauth_access_tokens: status=%s body=%.300s", r.status_code, r.text)
#         if r.status_code == 200 and r.json():
#             return r.json()[0].get("token"), user
#     except Exception as exc:
#         logger.warning("Failed to fetch Google OAuth token from Clerk: %s", exc)
#     return None, user


_arq_pool: ArqRedis | None = None


async def _get_or_create_arq_pool() -> ArqRedis:
    global _arq_pool
    if _arq_pool is None:
        _arq_pool = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
    return _arq_pool

class FolderService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_arq_pool(self) -> ArqRedis:
        return await _get_or_create_arq_pool()

    async def create_folder(self, drive_folder_url: str, user_id: str | None, client_ip: str = "unknown") -> FolderRead:
        # 1. Parse URL
        try:
            folder_id = drive.parse_folder_url(drive_folder_url)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        # 2. Cache check: match any non-error folder for this drive_folder_id
        result = await self.db.execute(
            select(Folder).where(
                Folder.drive_folder_id == folder_id,
                Folder.status.in_([FolderStatus.PENDING, FolderStatus.PROCESSING, FolderStatus.READY, FolderStatus.PARTIAL]),
                (Folder.expires_at.is_(None) | (Folder.expires_at > func.now())),
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
#             # Private folder access guard — verify before linking
#             if not existing.is_public:
#                 if user_id is None:
#                     raise HTTPException(
#                         status_code=403,
#                         detail="This is a private folder. Sign in with Google to access it.",
#                     )
#                 google_token, plan_user = await _get_google_token_for_user(self.db, user_id)
#                 if not google_token:
#                     raise HTTPException(
#                         status_code=403,
#                         detail="Connect your Google account to access private folders.",
#                     )
#                 try:
#                     await drive.get_folder_metadata(existing.drive_folder_id, oauth_token=google_token)
#                 except Exception:
#                     raise HTTPException(
#                         status_code=403,
#                         detail="You don't have access to this Drive folder.",
#                     )

#                 # Plan check: private folders require Pro (user already fetched above)
#                 if not plan_user or plan_user.plan != PlanType.PRO:
#                     raise HTTPException(
#                         status_code=403,
#                         detail="Private Drive folders require a Pro subscription.",
#                     )
            if user_id:
                await self.db.execute(
                    insert(UserFolder)
                    .values(user_id=uuid.UUID(user_id), folder_id=existing.id)
                    .on_conflict_do_nothing(constraint="uq_user_folder")
                )
                existing.expires_at = None  # auth user owns it now — permanent
                await self.db.commit()
            return FolderRead.model_validate(existing)

        # 2b. Lazy cleanup — delete any expired records for this Drive URL before creating a new one
        expired_result = await self.db.execute(
            select(Folder).where(
                Folder.drive_folder_id == folder_id,
                Folder.expires_at.isnot(None),
                Folder.expires_at <= func.now(),
            )
        )
        for expired in expired_result.scalars().all():
            # Skip if an auth user has since claimed it (shouldn't happen given expires_at check, but be safe)
            uf_check = await self.db.execute(
                select(UserFolder).where(UserFolder.folder_id == expired.id).limit(1)
            )
            if uf_check.scalar_one_or_none():
                continue
            try:
                await asyncio.to_thread(r2.delete_folder_images, str(expired.id))
            except Exception:
                logger.warning("Lazy cleanup: failed to delete R2 objects for expired folder %s", expired.id)
            await self.db.delete(expired)
        await self.db.commit()
        
        # 3. User lookup + rolling-window rate limit (before any Drive API calls)
        plan = PlanType.FREE
        user: User | None = None
        if user_id:
            user = await self.db.get(User, uuid.UUID(user_id))
            plan = user.plan if user else PlanType.FREE

        if user_id is None:
            allowed, _ = await rate_limit.check_and_record_folder(
                f"anon:{client_ip}",
                settings.ANON_MAX_FOLDERS_PER_WINDOW,
                settings.FOLDER_RATE_WINDOW_HOURS,
            )
            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Folder limit reached ({settings.ANON_MAX_FOLDERS_PER_WINDOW} folders per "
                        f"{settings.FOLDER_RATE_WINDOW_HOURS}h). Sign in to add more."
                    ),
                )
        elif plan == PlanType.FREE:
            allowed, _ = await rate_limit.check_and_record_folder(
                f"user:{user_id}",
                settings.FREE_MAX_FOLDERS_PER_WINDOW,
                settings.FOLDER_RATE_WINDOW_HOURS,
            )
            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Folder limit reached ({settings.FREE_MAX_FOLDERS_PER_WINDOW} folders per 24h). "
                        f"Upgrade to Pro for 10 folders per day."
                    ),
                )
        elif plan == PlanType.PRO and settings.PRO_MAX_FOLDERS_PER_WINDOW > 0:
            allowed, _ = await rate_limit.check_and_record_folder(
                f"user:{user_id}",
                settings.PRO_MAX_FOLDERS_PER_WINDOW,
                settings.FOLDER_RATE_WINDOW_HOURS,
            )
            if not allowed:
                raise HTTPException(
                    status_code=429,
                    detail=(
                        f"Folder limit reached ({settings.PRO_MAX_FOLDERS_PER_WINDOW} folders per 24h). "
                        f"Upgrade to Max for unlimited folders."
                    ),
                )

        # 4. Validate folder exists on Drive + get metadata
        try:
            metadata = await drive.get_folder_metadata(folder_id)
        except Exception as exc:
            logger.warning("Drive folder metadata fetch failed: %s", exc)
            raise HTTPException(status_code=400, detail="Could not access Drive folder. Is it public?")

        try:
            images = await drive.list_images(folder_id)
        except Exception:
            raise HTTPException(status_code=400, detail="Could not list folder contents.")

        # 5. Image limit enforcement by tier
        image_count = len(images)
        if user_id is None:
            if image_count > settings.ANON_MAX_IMAGES_PER_FOLDER:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"This folder has {image_count} images. "
                        f"Sign in and upgrade to Pro to index folders with up to {settings.PRO_MAX_IMAGES_PER_FOLDER} images."
                    ),
                )
        else:
            if plan == PlanType.FREE and image_count > settings.FREE_MAX_IMAGES_PER_FOLDER:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"This folder has {image_count} images. "
                        f"Upgrade to Pro to index folders with up to {settings.PRO_MAX_IMAGES_PER_FOLDER} images."
                    ),
                )
            elif plan == PlanType.PRO and image_count > settings.PRO_MAX_IMAGES_PER_FOLDER:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"This folder has {image_count} images, which exceeds the Pro limit of "
                        f"{settings.PRO_MAX_IMAGES_PER_FOLDER}. "
                        f"Please split it into subfolders of {settings.PRO_MAX_IMAGES_PER_FOLDER} or fewer images."
                    ),
                )
            elif plan == PlanType.MAX and settings.MAX_MAX_IMAGES_PER_FOLDER > 0 and image_count > settings.MAX_MAX_IMAGES_PER_FOLDER:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"This folder has {image_count} images, which exceeds the Max limit of "
                        f"{settings.MAX_MAX_IMAGES_PER_FOLDER}."
                    ),
                )

        # 6. Create folder record
        folder = Folder(
            user_id=user_id,
            drive_folder_id=folder_id,
            name=metadata.get("name", ""),
            is_public=True,
            status=FolderStatus.PENDING,
            image_count=image_count,
            expires_at=datetime.now(timezone.utc) + settings.anon_folder_ttl if user_id is None else None,
        )
        self.db.add(folder)
        await self.db.commit()
        await self.db.refresh(folder)

        # 7. Add user_folders entry for authenticated users
        if user_id:
            self.db.add(UserFolder(user_id=uuid.UUID(user_id), folder_id=folder.id))
            await self.db.commit()

        # 8. Enqueue indexing job
        try:
            pool = await self._get_arq_pool()
            await pool.enqueue_job("index_folder", str(folder.id))
        except Exception:
            logger.error("Failed to enqueue indexing job for folder %s", folder.id, exc_info=True)
            await self.db.delete(folder)
            await self.db.commit()
            raise HTTPException(status_code=503, detail="Could not queue indexing — please try again")

        return FolderCreated.model_validate(folder)

    async def list_folders(self, user_id: str | None, ids: list[uuid.UUID] | None = None) -> list[FolderRead]:
        if user_id:
            result = await self.db.execute(
                select(Folder)
                .join(UserFolder, UserFolder.folder_id == Folder.id)
                .where(UserFolder.user_id == uuid.UUID(user_id))
            )
        else:
            # Anonymous: only return folders explicitly requested (matched against localStorage IDs)
            if not ids:
                return []
            result = await self.db.execute(
                select(Folder).where(
                    Folder.user_id.is_(None),
                    Folder.id.in_(ids),
                    (Folder.expires_at.is_(None) | (Folder.expires_at > func.now())),
                )
            )
        folders = result.scalars().all()
        return [FolderRead.model_validate(f) for f in folders]

    async def get_folder_status(self, folder_id: str, user_id: str | None = None) -> FolderStatusResponse:
        folder = await self.db.get(Folder, uuid.UUID(folder_id))
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")

        # Private folders: require auth + ownership — always 404, never 403
        if not folder.is_public:
            if user_id is None:
                raise HTTPException(status_code=404, detail="Folder not found")
            uf_result = await self.db.execute(
                select(UserFolder).where(
                    UserFolder.user_id == uuid.UUID(user_id),
                    UserFolder.folder_id == folder.id,
                )
            )
            if not uf_result.scalar_one_or_none():
                raise HTTPException(status_code=404, detail="Folder not found")

        return FolderStatusResponse(
            status=folder.status,
            error_message=folder.error_message,
            image_count=folder.image_count,
            images_processed=folder.images_processed,
        )

    async def delete_folder(self, folder_id: str, user_id: str | None, claim_token: uuid.UUID | None = None) -> None:
        folder = await self.db.get(Folder, uuid.UUID(folder_id))
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")

        if user_id:
            # Check the user is linked to this folder
            uf_result = await self.db.execute(
                select(UserFolder).where(
                    UserFolder.user_id == uuid.UUID(user_id),
                    UserFolder.folder_id == folder.id,
                )
            )
            uf = uf_result.scalar_one_or_none()
            if not uf:
                # Private folder: 404 to avoid revealing existence; public folder: 403
                if not folder.is_public:
                    raise HTTPException(status_code=404, detail="Folder not found")
                raise HTTPException(status_code=403, detail="Not your folder")

            # Remove the user's link
            await self.db.delete(uf)
            await self.db.commit()

            # Count remaining links
            remaining_result = await self.db.execute(
                select(func.count(UserFolder.id)).where(UserFolder.folder_id == folder.id)
            )
            remaining = remaining_result.scalar()

            if remaining == 0:
                # No more users linked — delete folder and R2 assets regardless of origin.
                try:
                    await asyncio.to_thread(r2.delete_folder_images, str(folder.id))
                except Exception:
                    pass
                await self.db.delete(folder)
                await self.db.commit()
        else:
            # Anonymous users no longer server-delete folders; TTL cleanup handles it.
            # The frontend removes the folder from local state only.
            return

    async def reindex_folder(self, folder_id: str, user_id: str | None, claim_token: uuid.UUID | None = None) -> None:
        folder = await self.db.get(Folder, uuid.UUID(folder_id))
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")

        if user_id:
            # Ownership check via user_folders
            uf_result = await self.db.execute(
                select(UserFolder).where(
                    UserFolder.user_id == uuid.UUID(user_id),
                    UserFolder.folder_id == folder.id,
                )
            )
            if not uf_result.scalar_one_or_none():
                if not folder.is_public:
                    raise HTTPException(status_code=404, detail="Folder not found")
                raise HTTPException(status_code=403, detail="Not your folder")
        else:
            if folder.user_id is not None:
                if not folder.is_public:
                    raise HTTPException(status_code=404, detail="Folder not found")
                raise HTTPException(status_code=403, detail="Not your folder")

            if claim_token is None or folder.claim_token != claim_token:
                raise HTTPException(status_code=403, detail="Invalid or missing claim token")

        # Delete existing embeddings
        await self.db.execute(
            delete(ImageEmbedding).where(ImageEmbedding.folder_id == folder.id)
        )
        folder.images_processed = 0
        folder.status = FolderStatus.PENDING
        folder.error_message = None
        await self.db.commit()

        # Re-enqueue
        try:
            pool = await self._get_arq_pool()
            await pool.enqueue_job("index_folder", str(folder.id))
        except Exception:
            logger.error("Failed to enqueue reindex job for folder %s", folder.id, exc_info=True)
            raise HTTPException(status_code=503, detail="Could not queue indexing — please try again")

    async def resume_folder(self, folder_id: str, user_id: str | None, claim_token: uuid.UUID | None = None) -> None:
        folder = await self.db.get(Folder, uuid.UUID(folder_id))
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found")

        if user_id:
            uf_result = await self.db.execute(
                select(UserFolder).where(
                    UserFolder.user_id == uuid.UUID(user_id),
                    UserFolder.folder_id == folder.id,
                )
            )
            if not uf_result.scalar_one_or_none():
                if not folder.is_public:
                    raise HTTPException(status_code=404, detail="Folder not found")
                raise HTTPException(status_code=403, detail="Not your folder")
        else:
            if folder.user_id is not None:
                if not folder.is_public:
                    raise HTTPException(status_code=404, detail="Folder not found")
                raise HTTPException(status_code=403, detail="Not your folder")

            if claim_token is None or folder.claim_token != claim_token:
                raise HTTPException(status_code=403, detail="Invalid or missing claim token")

        # Set back to PENDING so polling resumes — do NOT delete embeddings
        folder.status = FolderStatus.PENDING
        folder.error_message = None
        await self.db.commit()

        try:
            pool = await self._get_arq_pool()
            await pool.enqueue_job("index_folder", str(folder.id))
        except Exception:
            logger.error("Failed to enqueue resume job for folder %s", folder.id, exc_info=True)
            raise HTTPException(status_code=503, detail="Could not queue indexing — please try again")

    async def claim_folders(self, user_id: str, body: FolderClaimRequest) -> int:
        """Re-associate anonymous folders to the authenticated user via user_folders. Returns count claimed."""
        folder_ids = [item.folder_id for item in body.folders]
        claim_map = {item.folder_id: item.claim_token for item in body.folders}

        result = await self.db.execute(select(Folder).where(Folder.id.in_(folder_ids)))
        folders = result.scalars().all()

        claimed = 0
        for folder in folders:
            if folder.user_id is None and folder.claim_token == claim_map.get(folder.id):
                await self.db.execute(
                    insert(UserFolder)
                    .values(user_id=uuid.UUID(user_id), folder_id=folder.id)
                    .on_conflict_do_nothing(constraint="uq_user_folder")
                )
                folder.expires_at = None  # claimed — folder now lives indefinitely
                claimed += 1
        if claimed:
            await self.db.commit()
        return claimed
