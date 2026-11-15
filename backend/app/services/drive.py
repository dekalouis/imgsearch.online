import asyncio
import logging
import random
import re

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

DRIVE_FOLDER_PATTERNS = [
    re.compile(r"folders/([a-zA-Z0-9_-]+)"),
    re.compile(r"folderview\?id=([a-zA-Z0-9_-]+)"),
]

IMAGE_MIMES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "image/tiff",
}

API_BASE = "https://www.googleapis.com/drive/v3"


def parse_folder_url(url: str) -> str:
    """Extract folder ID from a Google Drive URL."""
    from urllib.parse import urlparse
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname or ""
        if hostname != "drive.google.com":
            raise ValueError(f"URL must be a Google Drive link (got: {hostname!r})")
    except ValueError:
        raise
    except Exception:
        raise ValueError(f"Invalid URL: {url}")
    for pattern in DRIVE_FOLDER_PATTERNS:
        match = pattern.search(url)
        if match:
            return match.group(1)
    raise ValueError(f"Could not parse folder ID from URL: {url}")


async def _request_with_backoff(
    client: httpx.AsyncClient,
    url: str,
    params: dict,
    headers: dict | None = None,
    max_retries: int = 6,
) -> dict:
    """GET request with exponential backoff on 429/403."""
    for attempt in range(max_retries):
        resp = await client.get(url, params=params, headers=headers or {})
        if resp.status_code in (429, 403) and attempt < max_retries - 1:
            delay = min(2**attempt, 32) + random.uniform(0, 1)
            await asyncio.sleep(delay)
            continue
        resp.raise_for_status()
        return resp.json()
    raise httpx.HTTPStatusError("Max retries exceeded", request=resp.request, response=resp)


async def get_folder_metadata(
    folder_id: str,
    api_key: str | None = None,
    oauth_token: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict:
    """Get folder name and validate it exists.

    Uses oauth_token when provided (logged-in users, supports private folders).
    Falls back to api_key for public folders. Pass a shared client to reuse connections.
    """
    params: dict = {"fields": "id,name,mimeType", "supportsAllDrives": "true"}
    headers: dict = {}
    if oauth_token:
        headers["Authorization"] = f"Bearer {oauth_token}"
    else:
        params["key"] = api_key or settings.GOOGLE_API_KEY

    if client is not None:
        return await _request_with_backoff(client, f"{API_BASE}/files/{folder_id}", params=params, headers=headers)

    async with httpx.AsyncClient() as c:
        return await _request_with_backoff(c, f"{API_BASE}/files/{folder_id}", params=params, headers=headers)


async def list_images(
    folder_id: str,
    api_key: str | None = None,
    oauth_token: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> list[dict]:
    """Recursively list all image files in a Drive folder.

    Uses oauth_token when provided (logged-in users, supports private folders).
    Falls back to api_key for public folders. Pass a shared client to reuse connections.
    """
    images: list[dict] = []
    folders_to_process = [folder_id]

    base_params: dict = {
        "fields": "nextPageToken,files(id,name,mimeType,size)",
        "pageSize": 1000,
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }
    headers: dict = {}
    if oauth_token:
        headers["Authorization"] = f"Bearer {oauth_token}"
    else:
        base_params["key"] = api_key or settings.GOOGLE_API_KEY

    own_client = client is None
    if own_client:
        client = httpx.AsyncClient()
    try:
        while folders_to_process:
            current_folder = folders_to_process.pop()
            page_token = None
            while True:
                params = {
                    **base_params,
                    "q": f"'{current_folder}' in parents and trashed = false",
                }
                if page_token:
                    params["pageToken"] = page_token

                data = await _request_with_backoff(client, f"{API_BASE}/files", params, headers)
                for f in data.get("files", []):
                    if f["mimeType"] in IMAGE_MIMES:
                        images.append(f)
                    elif f["mimeType"] == "application/vnd.google-apps.folder":
                        folders_to_process.append(f["id"])

                page_token = data.get("nextPageToken")
                if not page_token:
                    break
    finally:
        if own_client:
            await client.aclose()

    return images


async def download_image(
    file_id: str,
    client: httpx.AsyncClient | None = None,
    oauth_token: str | None = None,
) -> bytes:
    """Download file content from Drive.

    Auth fallback chain (first success wins):
      1. Caller-supplied oauth_token (Clerk per-user token for logged-in users)
      2. GOOGLE_OAUTH_TOKEN env var (dev-only fallback)
      3. Public direct-download URL (anonymous / no auth available)
    """
    # Prefer caller-supplied token (Clerk per-user), fall back to env var (dev only)
    oauth_token = oauth_token or (settings.GOOGLE_OAUTH_TOKEN if settings.IS_DEV else None)
    if oauth_token:
        result = await _download_with_oauth(file_id, oauth_token, client)
        if result is not None:
            return result
        logger.warning(
            "OAuth token rejected (401/403) for file %s — falling back to public URL",
            file_id,
        )

    return await _download_public(file_id, client)


async def _download_with_oauth(
    file_id: str, token: str, client: httpx.AsyncClient | None = None
) -> bytes | None:
    """Download via official Drive API using OAuth token.

    Returns None on 401/403 so the caller can fall back to another method.
    """
    own_client = client is None
    if own_client:
        client = httpx.AsyncClient()
    try:
        url = f"{API_BASE}/files/{file_id}"
        params = {"alt": "media", "supportsAllDrives": "true", "acknowledgeAbuse": "true"}
        headers = {"Authorization": f"Bearer {token}"}
        for attempt in range(8):
            try:
                resp = await client.get(
                    url, params=params, headers=headers,
                    follow_redirects=True, timeout=60.0,
                )
            except (httpx.ConnectError, httpx.ReadError, httpx.WriteError, httpx.PoolTimeout) as e:
                if attempt < 7:
                    delay = min(2**attempt, 64) + random.uniform(0, 1)
                    await asyncio.sleep(delay)
                    continue
                raise RuntimeError(f"Connection failed after 8 attempts: {e}") from e
            if resp.status_code in (401, 403):
                return None
            if resp.status_code in (429, 500, 503) and attempt < 7:
                delay = min(2**attempt, 64) + random.uniform(0, 1)
                await asyncio.sleep(delay)
                continue
            resp.raise_for_status()
            cl_str = resp.headers.get("content-length", "")
            if cl_str and int(cl_str) > 100 * 1024 * 1024:
                raise ValueError(f"File too large: {cl_str} bytes (max 100 MB)")
            content = resp.content
            if len(content) > 100 * 1024 * 1024:
                raise ValueError(f"File too large: {len(content)} bytes (max 100 MB)")
            return content
        raise RuntimeError("Max retries exceeded downloading image")
    finally:
        if own_client:
            await client.aclose()


async def _download_public(
    file_id: str, client: httpx.AsyncClient | None = None
) -> bytes:
    """Download via public direct-download URL (no auth, throttled)."""
    own_client = client is None
    if own_client:
        client = httpx.AsyncClient()
    try:
        url = f"https://drive.google.com/uc?id={file_id}&export=download"
        for attempt in range(8):
            try:
                resp = await client.get(url, follow_redirects=True, timeout=60.0)
            except (httpx.ConnectError, httpx.ReadError, httpx.WriteError, httpx.PoolTimeout) as e:
                if attempt < 7:
                    delay = min(2**attempt, 64) + random.uniform(0, 1)
                    await asyncio.sleep(delay)
                    continue
                raise RuntimeError(f"Connection failed after 8 attempts: {e}") from e
            if resp.status_code in (429, 403, 500, 503) and attempt < 7:
                delay = min(2**attempt, 64) + random.uniform(0, 1)
                await asyncio.sleep(delay)
                continue
            resp.raise_for_status()
            content = resp.content
            if len(content) > 100 * 1024 * 1024:
                raise ValueError(f"File too large: {len(content)} bytes (max 100 MB)")
            # Handle large-file virus scan warning page
            if b"<!DOCTYPE html>" in content[:100] or b"download_warning" in content[:1000]:
                confirm_token = None
                for name, value in resp.cookies.items():
                    if name.startswith("download_warning"):
                        confirm_token = value
                        break
                if confirm_token:
                    resp = await client.get(
                        url + f"&confirm={confirm_token}",
                        follow_redirects=True,
                        timeout=60.0,
                    )
                    resp.raise_for_status()
                    content = resp.content
                    if len(content) > 100 * 1024 * 1024:
                        raise ValueError(f"File too large after confirm: {len(content)} bytes (max 100 MB)")
            return content
        raise RuntimeError("Max retries exceeded downloading image")
    finally:
        if own_client:
            await client.aclose()
