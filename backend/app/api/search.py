from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user_id, get_db
from app.config import settings
from app.schemas.search import SearchRequest, SearchResponse
from app.services import rate_limit
from app.services.search_service import SearchService

router = APIRouter(prefix="/api", tags=["search"])


@router.post("/search", response_model=SearchResponse)
async def search_images(
    request: Request,
    body: SearchRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
) -> SearchResponse:
    client_ip = request.client.host if request.client else "unknown"
    rl_key = f"search:user:{user_id}" if user_id else f"search:ip:{client_ip}"
    allowed, _ = await rate_limit.check_rate_limit(rl_key, settings.SEARCH_RATE_PER_MINUTE, 60)
    if not allowed:
        raise HTTPException(status_code=429, detail="Search rate limit exceeded. Please slow down.")

    folder_allowed, _ = await rate_limit.check_rate_limit(
        f"search:folder:{body.folder_id}", settings.FOLDER_SEARCH_RATE_PER_MINUTE, 60
    )
    if not folder_allowed:
        raise HTTPException(status_code=429, detail="Too many searches on this folder. Please try again shortly.")

    return await SearchService(db).search(
        folder_id=body.folder_id,
        query=body.query,
        limit=body.limit,
        offset=body.offset,
        min_score=body.min_score,
        user_id=user_id,
    )
