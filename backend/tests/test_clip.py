"""
Tests for app/services/clip.py — retry logic on transient errors.
"""

import pytest
import httpx
from unittest.mock import AsyncMock, MagicMock, patch


def _make_response(status_code: int, body: dict | None = None):
    """Build a minimal mock httpx.Response."""
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.json = MagicMock(return_value=body or {})
    if status_code >= 400:
        resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            str(status_code),
            request=MagicMock(),
            response=resp,
        )
    else:
        resp.raise_for_status = MagicMock()
    return resp


class TestGetImageEmbeddingRetry:

    @pytest.mark.asyncio
    async def test_success_on_first_attempt(self):
        """Happy path — no retries needed."""
        from app.services.clip import get_image_embedding

        ok = _make_response(200, {"embedding": [0.1] * 1024})
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(return_value=ok)

        with patch("app.services.clip.settings") as mock_settings:
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            result = await get_image_embedding(b"fake_image", client=client)

        assert result == [0.1] * 1024
        assert client.post.await_count == 1

    @pytest.mark.asyncio
    async def test_retries_on_408_then_succeeds(self):
        """408 on first attempt → retried → succeeds on second attempt."""
        from app.services.clip import get_image_embedding

        fail = _make_response(408)
        ok = _make_response(200, {"embedding": [0.2] * 1024})
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(side_effect=[fail, ok])

        with patch("app.services.clip.settings") as mock_settings, \
             patch("app.services.clip.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            result = await get_image_embedding(b"fake_image", client=client)

        assert result == [0.2] * 1024
        assert client.post.await_count == 2
        mock_sleep.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_retries_exhausted_raises(self):
        """408 on all 3 attempts → exception is raised after the last attempt."""
        from app.services.clip import get_image_embedding

        fail = _make_response(408)
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(side_effect=[fail, fail, fail])

        with patch("app.services.clip.settings") as mock_settings, \
             patch("app.services.clip.asyncio.sleep", new_callable=AsyncMock):
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            with pytest.raises(httpx.HTTPStatusError):
                await get_image_embedding(b"fake_image", client=client)

        assert client.post.await_count == 3

    @pytest.mark.asyncio
    async def test_non_retryable_status_raises_immediately(self):
        """401 is not retryable — raises on first attempt without retry."""
        from app.services.clip import get_image_embedding

        fail = _make_response(401)
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(return_value=fail)

        with patch("app.services.clip.settings") as mock_settings, \
             patch("app.services.clip.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            with pytest.raises(httpx.HTTPStatusError):
                await get_image_embedding(b"fake_image", client=client)

        assert client.post.await_count == 1
        mock_sleep.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_timeout_exception_retried(self):
        """httpx.TimeoutException is retried like a 408."""
        from app.services.clip import get_image_embedding

        ok = _make_response(200, {"embedding": [0.3] * 1024})
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(side_effect=[httpx.TimeoutException("timed out"), ok])

        with patch("app.services.clip.settings") as mock_settings, \
             patch("app.services.clip.asyncio.sleep", new_callable=AsyncMock):
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            result = await get_image_embedding(b"fake_image", client=client)

        assert result == [0.3] * 1024
        assert client.post.await_count == 2

    @pytest.mark.asyncio
    async def test_empty_embedding_raises_value_error(self):
        """Modal returning an empty list raises ValueError rather than silently writing corrupt data."""
        from app.services.clip import get_image_embedding

        bad = _make_response(200, {"embedding": []})
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(return_value=bad)

        with patch("app.services.clip.settings") as mock_settings:
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            with pytest.raises(ValueError, match="invalid embedding"):
                await get_image_embedding(b"fake_image", client=client)

    @pytest.mark.asyncio
    async def test_null_embedding_raises_value_error(self):
        """Modal returning null embedding raises ValueError."""
        from app.services.clip import get_image_embedding

        bad = _make_response(200, {"embedding": None})
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(return_value=bad)

        with patch("app.services.clip.settings") as mock_settings:
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            with pytest.raises(ValueError, match="invalid embedding"):
                await get_image_embedding(b"fake_image", client=client)

    @pytest.mark.asyncio
    async def test_wrong_dimension_embedding_raises_value_error(self):
        """Modal returning wrong-dimension embedding raises ValueError at clip step, not db step."""
        from app.services.clip import get_image_embedding

        bad = _make_response(200, {"embedding": [0.1] * 512})  # ViT-L, not ViT-H/14
        client = AsyncMock(spec=httpx.AsyncClient)
        client.post = AsyncMock(return_value=bad)

        with patch("app.services.clip.settings") as mock_settings:
            mock_settings.MODAL_CLIP_URL = "https://fake.modal.run"
            mock_settings.MODAL_CLIP_SECRET = ""
            with pytest.raises(ValueError, match="512-dim"):
                await get_image_embedding(b"fake_image", client=client)

    @pytest.mark.asyncio
    async def test_no_url_raises_runtime_error(self):
        """Missing MODAL_CLIP_URL raises RuntimeError immediately."""
        from app.services.clip import get_image_embedding

        with patch("app.services.clip.settings") as mock_settings:
            mock_settings.MODAL_CLIP_URL = ""
            with pytest.raises(RuntimeError, match="MODAL_CLIP_URL"):
                await get_image_embedding(b"fake_image")
