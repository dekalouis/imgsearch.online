import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user_id, get_db
from app.config import settings
from app.schemas.folder import AnonMutateRequest, FolderClaimRequest, FolderCreate, FolderCreated, FolderRead, FolderStatusResponse
from app.services import rate_limit
from app.services.folder_service import FolderService

router = APIRouter(prefix="/api/folders", tags=["folders"])


@router.post("", response_model=FolderCreated, response_model_exclude_none=True, status_code=201)
async def create_folder(
    request: Request,
    body: FolderCreate,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    client_ip = request.client.host if request.client else "unknown"
    svc = FolderService(db)
    return await svc.create_folder(body.drive_folder_url, user_id, client_ip)


@router.get("", response_model=list[FolderRead])
async def list_folders(
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
    ids: str | None = Query(None),  # comma-separated UUIDs, used by anonymous callers only
):
    parsed_ids: list[uuid.UUID] | None = None
    if user_id is None and ids:
        try:
            parsed_ids = [uuid.UUID(i.strip()) for i in ids.split(",") if i.strip()][:100]
        except ValueError:
            parsed_ids = []
    svc = FolderService(db)
    return await svc.list_folders(user_id, parsed_ids)


@router.get("/{folder_id}/status", response_model=FolderStatusResponse)
async def get_folder_status(
    folder_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    client_ip = request.client.host if request.client else "unknown"
    rl_key = f"status:user:{user_id}" if user_id else f"status:ip:{client_ip}"
    allowed, _ = await rate_limit.check_rate_limit(rl_key, settings.STATUS_RATE_PER_MINUTE, 60)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many requests")
    svc = FolderService(db)
    return await svc.get_folder_status(str(folder_id), user_id)


@router.delete("/{folder_id}", status_code=204)
async def delete_folder(
    folder_id: uuid.UUID,
    body: AnonMutateRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    claim_token = body.claim_token if body else None
    svc = FolderService(db)
    await svc.delete_folder(str(folder_id), user_id, claim_token)


@router.post("/{folder_id}/reindex", status_code=202)
async def reindex_folder(
    folder_id: uuid.UUID,
    request: Request,
    body: AnonMutateRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    client_ip = request.client.host if request.client else "unknown"
    rl_key = f"reindex:user:{user_id}" if user_id else f"reindex:ip:{client_ip}"
    allowed, _ = await rate_limit.check_rate_limit(rl_key, settings.REINDEX_RATE_PER_HOUR, 3600)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many reindex requests. Please wait before trying again.")
    claim_token = body.claim_token if body else None
    svc = FolderService(db)
    await svc.reindex_folder(str(folder_id), user_id, claim_token)


@router.post("/{folder_id}/resume", status_code=202)
async def resume_folder(
    folder_id: uuid.UUID,
    request: Request,
    body: AnonMutateRequest | None = None,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    client_ip = request.client.host if request.client else "unknown"
    rl_key = f"resume:user:{user_id}" if user_id else f"resume:ip:{client_ip}"
    allowed, _ = await rate_limit.check_rate_limit(rl_key, settings.REINDEX_RATE_PER_HOUR, 3600)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many resume requests. Please wait before trying again.")
    claim_token = body.claim_token if body else None
    svc = FolderService(db)
    await svc.resume_folder(str(folder_id), user_id, claim_token)


@router.post("/claim", status_code=200)
async def claim_folders(
    body: FolderClaimRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_id),
):
    if user_id is None:
        raise HTTPException(status_code=403, detail="Sign in to claim folders")
    svc = FolderService(db)
    claimed = await svc.claim_folders(user_id, body)
    return {"claimed": claimed}
