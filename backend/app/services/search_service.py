import asyncio
import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.enums import FolderStatus
from app.models.folder import Folder
from app.models.image_embedding import ImageEmbedding
from app.models.user_folder import UserFolder
from app.schemas.search import SearchResponse, SearchResultItem
from app.services import text_encoder
from app.services.rate_limit import get_redis

logger = logging.getLogger(__name__)

_EMBED_CACHE_TTL = 86400   # 24 hours
_EMBED_CACHE_VER = "v1"    # bump when model or prompt templates change


async def _get_query_vector(query: str) -> list[float]:
    """Return text embedding for query, served from Redis cache when available.

    Cache key includes a version string so bumping _EMBED_CACHE_VER invalidates
    all entries when the model or prompt templates change.
    """
    key = f"embed:{_EMBED_CACHE_VER}:{hashlib.sha256(query.strip().encode()).hexdigest()}"
    redis = get_redis()
    try:
        cached = await redis.get(key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass  # Redis unavailable — fall through to encode

    vector = await asyncio.to_thread(text_encoder.encode_text, query)

    try:
        await redis.set(key, json.dumps(vector), ex=_EMBED_CACHE_TTL)
    except Exception:
        pass  # Redis unavailable — return vector without caching

    return vector


class SearchService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def search(
        self,
        folder_id: uuid.UUID,
        query: str,
        limit: int = 20,
        offset: int = 0,
        min_score: float = 0.15,
        user_id: str | None = None,
    ) -> SearchResponse:
        # 1. Validate folder exists
        folder: Folder | None = await self.db.get(Folder, folder_id)
        if folder is None:
            raise HTTPException(status_code=404, detail="Folder not found")

        # 1b. Ownership check for private folders — always 404, never 403 (per PRD)
        if not folder.is_public:
            if user_id is None:
                raise HTTPException(status_code=404, detail="Folder not found")
            uf = (await self.db.execute(
                select(UserFolder).where(
                    UserFolder.user_id == uuid.UUID(user_id),
                    UserFolder.folder_id == folder.id,
                )
            )).scalar_one_or_none()
            if uf is None:
                raise HTTPException(status_code=404, detail="Folder not found")

        if folder.status != FolderStatus.READY:
            raise HTTPException(
                status_code=409,
                detail=f"Folder is not ready for search (status: {folder.status.value})",
            )

        # 2. Encode query text — cached in Redis, runs in thread pool (non-blocking)
        query_vector = await _get_query_vector(query)

        # 3. pgvector cosine distance search — filter by min_score (score = 1 - distance)
        dist_col = ImageEmbedding.embedding.cosine_distance(query_vector).label("distance")
        max_distance = 1.0 - min_score
        base_filter = [
            ImageEmbedding.folder_id == folder_id,
            dist_col <= max_distance,
        ]

        stmt = (
            select(ImageEmbedding, dist_col)
            .where(*base_filter)
            .order_by(dist_col)
            .limit(limit)
            .offset(offset)
        )
        rows = (await self.db.execute(stmt)).all()

        # 4. Count total matches above threshold (for accurate pagination)
        count_stmt = (
            select(func.count())
            .select_from(ImageEmbedding)
            .where(*base_filter)
        )
        total: int = (await self.db.execute(count_stmt)).scalar_one()

        # 5. Build response — score = 1 - cosine_distance (higher = more similar)
        items = [
            SearchResultItem(
                id=row.ImageEmbedding.id,
                filename=row.ImageEmbedding.filename,
                drive_file_id=row.ImageEmbedding.drive_file_id,
                thumbnail_r2_key=row.ImageEmbedding.thumbnail_r2_key,
                preview_r2_key=row.ImageEmbedding.preview_r2_key,
                file_size=row.ImageEmbedding.file_size,
                width=row.ImageEmbedding.width,
                height=row.ImageEmbedding.height,
                score=round(1.0 - row.distance, 6),
            )
            for row in rows
        ]

        # Relative noise floor — tightens when CLIP is uncertain (low top score).
        # High confidence (top >= 0.22): keep anything within 70% of top.
        #   e.g. top=0.235 → floor=0.165 — trims crowd shots from an action query.
        # Low confidence (top < 0.22): tighten to 88% — compressed score bands mean
        #   CLIP can't distinguish well, so we surface fewer but cleaner results.
        #   e.g. top=0.184 → floor=0.162 — cuts most of the ambiguous tail.
        if items and offset == 0:
            top = items[0].score
            ratio = 0.70 if top >= 0.22 else 0.88
            score_floor = top * ratio
            items = [item for item in items if item.score >= score_floor]

        # 6. Update last_searched_at and extend TTL for anonymous folders
        now = datetime.now(timezone.utc)
        folder.last_searched_at = now
        if folder.expires_at is not None:  # anonymous folder — reset TTL on activity
            new_expiry = now + settings.anon_folder_ttl
            if new_expiry > folder.expires_at:
                folder.expires_at = new_expiry
        await self.db.commit()

        return SearchResponse(results=items, total=total)
