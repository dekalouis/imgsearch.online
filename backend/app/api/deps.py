import asyncio
import json
import logging
import time
from collections.abc import AsyncGenerator

import jwt as pyjwt
import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import async_session
from app.models.user import User

logger = logging.getLogger(__name__)

_bearer = HTTPBearer(auto_error=False)

# Module-level JWKS cache (refreshed every hour)
_jwks_cache: dict = {}
_jwks_cache_time: float = 0
_jwks_lock = asyncio.Lock()


async def get_db() -> AsyncGenerator[AsyncSession]:
    async with async_session() as session:
        yield session


async def _get_clerk_jwks() -> dict:
    global _jwks_cache, _jwks_cache_time
    if time.time() - _jwks_cache_time < 3600 and _jwks_cache:
        return _jwks_cache
    async with _jwks_lock:
        # Double-check after acquiring the lock — another coroutine may have refreshed already
        if time.time() - _jwks_cache_time < 3600 and _jwks_cache:
            return _jwks_cache
        try:
            async with httpx.AsyncClient() as client:
                r = await client.get(
                    f"{settings.CLERK_API_URL}/jwks",
                    headers={"Authorization": f"Bearer {settings.CLERK_SECRET_KEY}"},
                    timeout=5.0,
                )
            if r.status_code == 200:
                _jwks_cache = r.json()
                _jwks_cache_time = time.time()
        except Exception:
            logger.debug("Failed to fetch Clerk JWKS", exc_info=True)
    return _jwks_cache


async def _verify_clerk_token(token: str) -> str | None:
    """Verify a Clerk session JWT using JWKS and return the Clerk user ID, or None if invalid."""
    if not settings.CLERK_SECRET_KEY:
        return None
    try:
        header = pyjwt.get_unverified_header(token)
        kid = header.get("kid")

        jwks = await _get_clerk_jwks()
        key_data = next((k for k in jwks.get("keys", []) if k.get("kid") == kid), None)
        if not key_data:
            logger.debug("No matching JWKS key for kid=%s", kid)
            return None

        public_key = pyjwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key_data))
        payload = pyjwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            options={"verify_aud": False},  # Clerk uses azp, not aud
        )
        # Validate azp (authorized party) to reject tokens issued for other Clerk apps
        azp = payload.get("azp")
        if settings.CLERK_PUBLISHABLE_KEY and azp != settings.CLERK_PUBLISHABLE_KEY:
            logger.debug("JWT azp mismatch: expected=%s got=%s", settings.CLERK_PUBLISHABLE_KEY, azp)
            return None
        return payload.get("sub")
    except Exception:
        logger.debug("Clerk JWT verification failed", exc_info=True)
        return None


async def _get_or_create_user(db: AsyncSession, clerk_id: str) -> str:
    """Return internal user UUID for a Clerk user ID, creating the user if needed."""
    result = await db.execute(select(User).where(User.clerk_id == clerk_id))
    user = result.scalar_one_or_none()
    if user is None:
        email = ""
        name = ""
        try:
            async with httpx.AsyncClient() as client:
                r = await client.get(
                    f"{settings.CLERK_API_URL}/users/{clerk_id}",
                    headers={"Authorization": f"Bearer {settings.CLERK_SECRET_KEY}"},
                    timeout=5.0,
                )
            if r.status_code == 200:
                data = r.json()
                primary_email = next(
                    (e["email_address"] for e in data.get("email_addresses", [])
                     if e["id"] == data.get("primary_email_address_id")),
                    "",
                )
                email = primary_email
                name = f"{data.get('first_name', '')} {data.get('last_name', '')}".strip()
        except Exception:
            logger.debug("Could not fetch Clerk user details", exc_info=True)

        user = User(clerk_id=clerk_id, email=email, name=name)
        db.add(user)
        try:
            await db.commit()
            await db.refresh(user)
        except IntegrityError:
            await db.rollback()
            # Another concurrent request already created this user — fetch it
            result = await db.execute(select(User).where(User.clerk_id == clerk_id))
            user = result.scalar_one()
    return str(user.id)


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> str | None:
    """Return the internal user UUID for a valid Clerk session token, or None for anonymous.
    Raises 401 if a token is provided but cannot be verified."""
    if not credentials:
        return None  # No token — anonymous request
    clerk_id = await _verify_clerk_token(credentials.credentials)
    if not clerk_id:
        raise HTTPException(status_code=401, detail="Invalid or expired session token")
    return await _get_or_create_user(db, clerk_id)
