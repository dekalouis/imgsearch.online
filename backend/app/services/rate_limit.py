import logging
import time

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)

_redis_pool: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    """Public accessor for the shared Redis client."""
    return _get_redis()


def _get_redis() -> aioredis.Redis:
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(settings.REDIS_URL, decode_responses=False)
    return _redis_pool


async def check_and_record_folder(key: str, max_count: int, window_hours: int) -> tuple[bool, int]:
    """Check if key is under the rolling-window folder limit, and record the attempt if allowed.

    Returns (allowed, current_count).
    Uses a Redis sorted set keyed by timestamp for a true rolling window.
    Does NOT record if the limit is already reached.
    Fails closed if Redis is unavailable.
    """
    client = _get_redis()
    now = time.time()
    window_seconds = window_hours * 3600
    cutoff = now - window_seconds
    redis_key = f"folder_rl:{key}"

    # Remove stale entries, then count what's left
    try:
        pipe = client.pipeline()
        pipe.zremrangebyscore(redis_key, 0, cutoff)
        pipe.zcard(redis_key)
        _, count = await pipe.execute()
    except Exception:
        logger.warning("Rate limit Redis unavailable — failing closed (check_and_record_folder)")
        return False, 0

    if count >= max_count:
        return False, count

    # Record this attempt with TTL headroom
    try:
        pipe = client.pipeline()
        pipe.zadd(redis_key, {str(now): now})
        pipe.expire(redis_key, int(window_seconds) + 60)
        await pipe.execute()
    except Exception:
        logger.warning("Rate limit Redis unavailable — could not record folder attempt")

    return True, count + 1


async def check_rate_limit(key: str, max_count: int, window_seconds: int) -> tuple[bool, int]:
    """Generic sliding-window rate limit. Returns (allowed, current_count).

    Uses the same Redis sorted-set approach as check_and_record_folder.
    Does NOT record if the limit is already reached.
    Fails closed if Redis is unavailable.
    """
    client = _get_redis()
    now = time.time()
    cutoff = now - window_seconds
    redis_key = f"rl:{key}"

    try:
        pipe = client.pipeline()
        pipe.zremrangebyscore(redis_key, 0, cutoff)
        pipe.zcard(redis_key)
        _, count = await pipe.execute()
    except Exception:
        logger.warning("Rate limit Redis unavailable — failing closed (check_rate_limit)")
        return False, 0

    if count >= max_count:
        return False, count

    try:
        pipe = client.pipeline()
        pipe.zadd(redis_key, {str(now): now})
        pipe.expire(redis_key, window_seconds + 60)
        await pipe.execute()
    except Exception:
        logger.warning("Rate limit Redis unavailable — could not record rate limit attempt")

    return True, count + 1
