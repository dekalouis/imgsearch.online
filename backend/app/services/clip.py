import asyncio
import base64
import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
_MAX_RETRIES = 3


async def get_image_embedding(
    image_bytes: bytes, client: httpx.AsyncClient | None = None
) -> list[float]:
    """Get 1024-dim CLIP ViT-H/14 embedding from Modal endpoint."""
    url = settings.MODAL_CLIP_URL
    if not url:
        raise RuntimeError(
            "MODAL_CLIP_URL is not set. Deploy modal_clip.py first: modal deploy modal_clip.py"
        )

    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(timeout=30.0)

    try:
        b64 = base64.b64encode(image_bytes).decode()
        headers = {}
        if settings.MODAL_CLIP_SECRET:
            headers["Authorization"] = f"Bearer {settings.MODAL_CLIP_SECRET}"

        for attempt in range(_MAX_RETRIES):
            try:
                resp = await client.post(url, json={"image_b64": b64}, headers=headers)
                resp.raise_for_status()
                embedding = resp.json().get("embedding")
                if not embedding or not isinstance(embedding, list):
                    raise ValueError(f"Modal returned invalid embedding: {embedding!r}")
                if len(embedding) != 1024:
                    raise ValueError(f"Modal returned {len(embedding)}-dim embedding, expected 1024")
                return embedding
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in _RETRYABLE_STATUS or attempt == _MAX_RETRIES - 1:
                    raise
                logger.warning(
                    "CLIP returned %s, retrying (%d/%d)",
                    exc.response.status_code, attempt + 1, _MAX_RETRIES,
                )
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                if attempt == _MAX_RETRIES - 1:
                    raise
                logger.warning("CLIP request failed: %s, retrying (%d/%d)", exc, attempt + 1, _MAX_RETRIES)
            await asyncio.sleep(2.0 ** attempt)  # 1s, 2s before retries 2 and 3

        raise RuntimeError("unreachable")
    finally:
        if own_client:
            await client.aclose()
