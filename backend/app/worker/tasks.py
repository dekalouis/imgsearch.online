import asyncio
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import delete as sa_delete, update as sa_update
from sqlalchemy import func, not_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.sql import exists

from app.config import settings
from app.models.enums import FolderStatus, PlanType
from app.models.folder import Folder
from app.models.image_embedding import ImageEmbedding
from app.models.lemonsqueezy_event import LemonSqueezyEvent
from app.models.user import User
from app.models.user_folder import UserFolder
from app.services import clip, drive, imaging, r2

logger = logging.getLogger(__name__)


async def _process_image(
    sem: asyncio.Semaphore,
    file_info: dict,
    folder_id: str,
    session_factory,
    http_client: httpx.AsyncClient,
    index: int = 0,
    total: int = 0,
) -> bool:
    """Process a single image. Returns True on success."""
    async with sem:
        file_id = file_info["id"]
        filename = file_info["name"]
        mime_type = file_info["mimeType"]
        file_size = int(file_info.get("size", 0))
        tag = f"[{index}/{total}]"
        step = "download"
        img_start = time.monotonic()
        timings: dict[str, float] = {}
        uploaded_r2_keys: list[str] = []

        try:
            # 0. Abort early if the folder was deleted while we were processing
            async with session_factory() as session:
                if not await session.get(Folder, folder_id):
                    logger.info("%s folder %s deleted — skipping", tag, folder_id)
                    return False

            # 1. Download (reuse shared client)
            t0 = time.monotonic()
            raw_bytes = await drive.download_image(file_id, client=http_client)
            timings["download"] = time.monotonic() - t0

            # 2. Resize to preview (max 1024px)
            step = "resize"
            t0 = time.monotonic()
            preview_bytes, width, height = imaging.resize_image(raw_bytes, 1024)

            # 3. Thumbnail (400px wide)
            thumb_bytes = imaging.make_thumbnail(raw_bytes, 400)
            del raw_bytes  # free original download before holding preview + thumb in memory
            timings["resize"] = time.monotonic() - t0

            # 4-5. Upload to R2 (non-blocking — runs boto3 in thread pool)
            step = "r2"
            t0 = time.monotonic()
            preview_key = f"folders/{folder_id}/{file_id}_preview.webp"
            thumb_key = f"folders/{folder_id}/{file_id}_thumb.webp"
            preview_bytes_upload, thumb_bytes_upload = await asyncio.gather(
                r2.upload_image_async(preview_key, preview_bytes),
                r2.upload_image_async(thumb_key, thumb_bytes),
                return_exceptions=True,
            )
            if isinstance(preview_bytes_upload, BaseException):
                raise preview_bytes_upload
            uploaded_r2_keys.append(preview_key)
            if isinstance(thumb_bytes_upload, BaseException):
                raise thumb_bytes_upload
            uploaded_r2_keys.append(thumb_key)
            timings["r2"] = time.monotonic() - t0

            # 6. CLIP embedding — use its own client (separate timeout from Drive client)
            step = "clip"
            t0 = time.monotonic()
            embedding = await clip.get_image_embedding(preview_bytes)
            timings["clip"] = time.monotonic() - t0

            # 7. Upsert DB record — idempotent if worker runs twice on same folder
            step = "db"
            t0 = time.monotonic()
            async with session_factory() as session:
                stmt = pg_insert(ImageEmbedding).values(
                    id=uuid.uuid4(),
                    folder_id=folder_id,
                    drive_file_id=file_id,
                    filename=filename,
                    mime_type=mime_type,
                    thumbnail_r2_key=thumb_key,
                    preview_r2_key=preview_key,
                    file_size=file_size,
                    width=width,
                    height=height,
                    embedding=embedding,
                ).on_conflict_do_nothing(constraint="uq_image_folder_file")
                result = await session.execute(stmt)
                if result.rowcount == 0:
                    # Row already existed — clean up the R2 objects we just re-uploaded
                    await asyncio.gather(
                        *[r2.delete_image_async(k) for k in uploaded_r2_keys],
                        return_exceptions=True,
                    )
                else:
                    # Only increment when a new row was actually inserted — prevents
                    # over-counting when two workers race on the same folder
                    await session.execute(
                        sa_update(Folder)
                        .where(Folder.id == uuid.UUID(folder_id))
                        .values(images_processed=Folder.images_processed + 1)
                    )
                await session.commit()
            timings["db"] = time.monotonic() - t0

            total_s = time.monotonic() - img_start
            breakdown = ", ".join(f"{k} {v:.1f}s" for k, v in timings.items())
            logger.info("✓ %s %s — %.1fs (%s)", tag, filename, total_s, breakdown)
            return True
        except Exception as exc:
            elapsed = time.monotonic() - img_start
            logger.exception(
                "✗ %s %s — failed at %s (%.1fs elapsed): %s",
                tag, filename, step, elapsed, exc,
            )
            if uploaded_r2_keys:
                # Clean up whichever R2 objects were uploaded — no DB record will be written
                await asyncio.gather(
                    *[r2.delete_image_async(k) for k in uploaded_r2_keys],
                    return_exceptions=True,
                )
            return False


async def index_folder(ctx: dict, folder_id: str) -> None:
    """Index a Google Drive folder's images into pgvector."""
    session_factory = ctx["session_factory"]

    clerk_id_for_token: str | None = None
    folder_drive_folder_id: str = ""
    async with session_factory() as session:
        folder = await session.get(Folder, folder_id)
        if not folder:
            logger.error("Folder %s not found", folder_id)
            return
        folder.status = FolderStatus.PROCESSING
        folder_drive_folder_id = folder.drive_folder_id
        if folder.user_id:
            user = await session.get(User, folder.user_id)
            if user and user.clerk_id:
                clerk_id_for_token = user.clerk_id
        await session.commit()

    try:
        # Get image list from Drive
        images = await drive.list_images(folder_drive_folder_id)


#     # Fetch the folder owner's Google OAuth token from Clerk (if logged-in user)
#     google_token: str | None = None
#     if clerk_id_for_token:
#         google_token = await _get_clerk_google_token(clerk_id_for_token)
#         if google_token:
#             logger.info("Using Clerk OAuth token for folder %s", folder_id)
#         else:
#             logger.info("No Clerk OAuth token available for folder %s, using public URL fallback", folder_id)

#     try:
#         # Get image list from Drive
#         images = await drive.list_images(folder_drive_folder_id, oauth_token=google_token)

        # Update image_count and fetch existing embeddings in one session
        async with session_factory() as session:
            folder_obj = await session.get(Folder, folder_id)
            if folder_obj:
                folder_obj.image_count = len(images)
            result = await session.execute(
                select(ImageEmbedding.drive_file_id).where(
                    ImageEmbedding.folder_id == folder_id
                )
            )
            existing_ids = set(result.scalars().all())
            await session.commit()

        images_to_process = [img for img in images if img["id"] not in existing_ids]
        to_process = len(images_to_process)
        logger.info(
            "Starting indexing: %d images to process (%d already done, %d total)",
            to_process, len(existing_ids), len(images),
        )

        # Parallel processing — Modal handles up to 20 concurrent inputs per container
        sem = asyncio.Semaphore(20)
        folder_start = time.monotonic()
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0)) as http_client:
            tasks = [
                _process_image(
                    sem, img, folder_id, session_factory, http_client,
                    index=i + 1, total=to_process,
                )
                for i, img in enumerate(images_to_process)
            ]
            results = await asyncio.gather(*tasks)

        # Update processed count
        folder_elapsed = time.monotonic() - folder_start
        success_count = sum(1 for r in results if r)
        fail_count = to_process - success_count
        avg = folder_elapsed / to_process if to_process else 0
        mins, secs = divmod(folder_elapsed, 60)
        logger.info(
            "Indexing complete: %d/%d succeeded, %d failed — %dm %04.1fs total (avg %.1fs/image)",
            success_count, to_process, fail_count, int(mins), secs, avg,
        )
        async with session_factory() as session:
            folder_obj = await session.get(Folder, folder_id)
            if folder_obj:
                folder_obj.status = FolderStatus.PARTIAL if fail_count > 0 else FolderStatus.READY
                folder_obj.last_indexed_at = datetime.now(timezone.utc)
            await session.commit()

    except Exception as e:
        logger.exception("Fatal error indexing folder %s", folder_id)
        async with session_factory() as session:
            folder_obj = await session.get(Folder, folder_id)
            if folder_obj:
                folder_obj.status = FolderStatus.ERROR
                folder_obj.error_message = f"Indexing failed: {type(e).__name__}"
            await session.commit()


async def cleanup_stale_anonymous_folders(ctx: dict) -> None:
    """Delete anonymous folders whose TTL has expired and have no auth user links."""
    session_factory = ctx["session_factory"]

    async with session_factory() as session:
        result = await session.execute(
            select(Folder).where(
                Folder.user_id.is_(None),
                Folder.expires_at.isnot(None),
                Folder.expires_at < func.now(),
                # Skip folders that have been claimed by authenticated users
                not_(exists().where(UserFolder.folder_id == Folder.id)),
            )
        )
        stale_folders = result.scalars().all()

    if not stale_folders:
        logger.info("TTL cleanup: no stale anonymous folders found")
        return

    logger.info("TTL cleanup: deleting %d stale anonymous folders", len(stale_folders))
    for folder in stale_folders:
        # Re-check: folder may have been claimed between the bulk SELECT and now
        async with session_factory() as session:
            claimed = await session.execute(
                select(UserFolder).where(UserFolder.folder_id == folder.id).limit(1)
            )
            if claimed.scalar_one_or_none():
                logger.info("TTL cleanup: folder %s was claimed since SELECT, skipping", folder.id)
                continue

        try:
            # Delete R2 objects (best effort)
            await asyncio.to_thread(r2.delete_folder_images, str(folder.id))
        except Exception:
            logger.warning("TTL cleanup: failed to delete R2 objects for folder %s", folder.id)

        async with session_factory() as session:
            db_folder = await session.get(Folder, str(folder.id))
            if db_folder:
                await session.delete(db_folder)
                await session.commit()
                logger.info("TTL cleanup: deleted folder %s (%s)", folder.id, folder.name)


async def downgrade_expired_subscriptions(ctx: dict) -> None:
    """Downgrade Pro users whose subscription grace period has expired."""
    session_factory = ctx["session_factory"]
    now = datetime.now(timezone.utc)
    async with session_factory() as session:
        result = await session.execute(
            select(User).where(
                User.plan == PlanType.PRO,
                User.pro_expires_at.isnot(None),
                User.pro_expires_at < now,
            )
        )
        users = result.scalars().all()
        for user in users:
            user.plan = PlanType.FREE
            user.pro_expires_at = None
            logger.info("Downgraded user %s to FREE (grace period expired)", user.id)
        if users:
            await session.commit()
            logger.info("Downgraded %d expired Pro users", len(users))


async def cleanup_old_lemonsqueezy_events(ctx: dict) -> None:
    """Delete LemonSqueezyEvent idempotency records older than 90 days."""
    session_factory = ctx["session_factory"]
    cutoff = datetime.now(timezone.utc) - timedelta(days=90)
    async with session_factory() as session:
        result = await session.execute(
            sa_delete(LemonSqueezyEvent).where(LemonSqueezyEvent.processed_at < cutoff)
        )
        await session.commit()
        logger.info("LemonSqueezy event cleanup: deleted %d old records", result.rowcount)
