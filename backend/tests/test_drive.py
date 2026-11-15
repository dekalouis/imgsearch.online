"""
Tests for app/services/drive.py.

Covers:
- parse_folder_url: valid Drive URLs, docs subdomain, non-Google URLs, bare paths,
  folderview?id= format.
- _download_with_oauth: file-too-large guard (content-length header).
- _download_public: file-too-large guard (len(content) check).
- Normal successful downloads (both paths).
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ---------------------------------------------------------------------------
# parse_folder_url
# ---------------------------------------------------------------------------

class TestParseFolderUrl:
    """Unit tests for the parse_folder_url function."""

    def test_standard_drive_folder_url(self):
        """A standard drive.google.com/drive/folders/<id> URL extracts the folder ID."""
        from app.services.drive import parse_folder_url

        folder_id = parse_folder_url(
            "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUv"
        )
        assert folder_id == "1AbCdEfGhIjKlMnOpQrStUv"

    def test_docs_subdomain_url(self):
        """A URL with the docs.google.com subdomain (still *.google.com) extracts the
        folder ID via the /folders/ pattern."""
        from app.services.drive import parse_folder_url

        folder_id = parse_folder_url(
            "https://docs.google.com/drive/folders/xyz_FOLDER_ID_abc"
        )
        assert folder_id == "xyz_FOLDER_ID_abc"

    def test_non_google_url_raises_value_error(self):
        """A non-Google URL raises ValueError with 'Google Drive' in the message."""
        from app.services.drive import parse_folder_url

        with pytest.raises(ValueError, match="Google Drive"):
            parse_folder_url("https://evil.com/folders/abc123")

    def test_bare_path_no_hostname_raises_value_error(self):
        """A bare path string with no hostname raises ValueError."""
        from app.services.drive import parse_folder_url

        with pytest.raises(ValueError):
            parse_folder_url("/folders/abc123")

    def test_folderview_query_param_format(self):
        """The folderview?id=<folder_id> URL format is supported."""
        from app.services.drive import parse_folder_url

        folder_id = parse_folder_url(
            "https://drive.google.com/folderview?id=FOLDER_ID_9876"
        )
        assert folder_id == "FOLDER_ID_9876"

    def test_url_with_trailing_path_segments(self):
        """Extra path segments after the folder ID do not break parsing."""
        from app.services.drive import parse_folder_url

        folder_id = parse_folder_url(
            "https://drive.google.com/drive/folders/FOLDER123/view?usp=sharing"
        )
        assert folder_id == "FOLDER123"

    def test_non_google_url_with_folders_path_raises(self):
        """A URL that contains '/folders/' but is not a Google domain raises ValueError."""
        from app.services.drive import parse_folder_url

        with pytest.raises(ValueError, match="Google Drive"):
            parse_folder_url("https://notgoogle.com/drive/folders/FOLDER123")

    def test_empty_string_raises_value_error(self):
        """An empty string raises ValueError."""
        from app.services.drive import parse_folder_url

        with pytest.raises(ValueError):
            parse_folder_url("")


# ---------------------------------------------------------------------------
# _download_with_oauth
# ---------------------------------------------------------------------------

class TestDownloadWithOauth:
    """Tests for the _download_with_oauth internal function."""

    @pytest.mark.asyncio
    async def test_file_too_large_content_length_header_raises(self):
        """When the response includes content-length > 100 MB, ValueError is raised
        before reading the response body."""
        from app.services.drive import _download_with_oauth

        mock_response = MagicMock()
        mock_response.status_code = 200
        # 200 MB — exceeds the 100 MB limit
        mock_response.headers = {"content-length": str(200 * 1024 * 1024)}
        mock_response.content = b"x" * 1024  # content itself doesn't matter

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)

        with pytest.raises(ValueError, match="too large"):
            await _download_with_oauth("file_too_big", "oauth_token_abc", mock_client)

    @pytest.mark.asyncio
    async def test_401_returns_none(self):
        """A 401 response from the Drive API returns None (signals fallback to public URL)."""
        from app.services.drive import _download_with_oauth

        mock_response = MagicMock()
        mock_response.status_code = 401
        mock_response.headers = {}

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)

        result = await _download_with_oauth("file_401", "token_abc", mock_client)
        assert result is None

    @pytest.mark.asyncio
    async def test_403_returns_none(self):
        """A 403 response returns None (falls back to public URL)."""
        from app.services.drive import _download_with_oauth

        mock_response = MagicMock()
        mock_response.status_code = 403
        mock_response.headers = {}

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)

        result = await _download_with_oauth("file_403", "token_abc", mock_client)
        assert result is None

    @pytest.mark.asyncio
    async def test_successful_oauth_download_returns_bytes(self):
        """A normal 200 response under the 100 MB limit returns the content bytes."""
        from app.services.drive import _download_with_oauth

        content = b"fake image data" * 100
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {"content-length": str(len(content))}
        mock_response.content = content
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)

        result = await _download_with_oauth("file_ok", "token_ok", mock_client)
        assert result == content


# ---------------------------------------------------------------------------
# _download_public
# ---------------------------------------------------------------------------

class TestDownloadPublic:
    """Tests for the _download_public internal function."""

    @pytest.mark.asyncio
    async def test_file_too_large_content_body_raises(self):
        """When len(response.content) > 100 MB, ValueError is raised even if no
        content-length header is present."""
        from app.services.drive import _download_public

        # 101 MB of content
        large_content = b"x" * (101 * 1024 * 1024)

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = large_content
        mock_response.headers = {}
        mock_response.cookies = {}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)

        with pytest.raises(ValueError, match="too large"):
            await _download_public("file_huge", mock_client)

    @pytest.mark.asyncio
    async def test_normal_download_returns_bytes(self):
        """A normal public download under the size limit returns the content bytes."""
        from app.services.drive import _download_public

        content = b"normal image bytes"
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = content
        mock_response.headers = {}
        mock_response.cookies = {}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)

        result = await _download_public("file_normal", mock_client)
        assert result == content

    @pytest.mark.asyncio
    async def test_html_response_without_confirm_cookie_returns_content(self):
        """If the response looks like an HTML page but there is no download_warning
        cookie, the raw content is returned as-is (no second fetch)."""
        from app.services.drive import _download_public

        # Simulate a small HTML response (e.g. virus-scan warning for very small test)
        html_content = b"<!DOCTYPE html><html>some content</html>"
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = html_content
        mock_response.headers = {}
        mock_response.cookies = {}  # no download_warning cookie
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)

        result = await _download_public("file_html_no_cookie", mock_client)
        assert result == html_content
        # Only one GET request (no confirm re-fetch)
        assert mock_client.get.await_count == 1
