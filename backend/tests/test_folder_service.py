"""
Tests for app/services/folder_service.py.

Covers:
- delete_folder: verifies asyncio.to_thread is called (not a direct sync call) when
  the last linked user deletes a folder.
- create_folder for anonymous users exceeding the image limit: HTTPException detail
  must contain "Sign in" (not "Upgrade to Pro").
- create_folder for free users exceeding the image limit: HTTPException detail must
  contain "Upgrade to Pro".
"""

import asyncio
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch, call

import pytest
from fastapi import HTTPException

from app.models.enums import FolderStatus, PlanType
from tests.conftest import make_folder, make_user


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _scalar_result(value):
    r = MagicMock()
    r.scalar_one_or_none.return_value = value
    r.scalar_one.return_value = value
    r.scalar.return_value = value
    r.scalars.return_value = MagicMock(all=MagicMock(return_value=[]))
    return r


def _make_user_folder(user_id, folder_id):
    uf = MagicMock()
    uf.user_id = user_id
    uf.folder_id = folder_id
    return uf


# ---------------------------------------------------------------------------
# delete_folder — R2 deletion via asyncio.to_thread
# ---------------------------------------------------------------------------

class TestDeleteFolder:
    """Tests for FolderService.delete_folder."""

    @pytest.mark.asyncio
    async def test_last_user_delete_calls_asyncio_to_thread_for_r2(self):
        """When the last linked user deletes their folder, R2 cleanup is performed via
        asyncio.to_thread(r2.delete_folder_images, ...) rather than a direct sync call.

        This ensures the blocking boto3 call does not block the event loop.
        """
        from app.services.folder_service import FolderService
        from app.services import r2

        folder = make_folder(status=FolderStatus.READY)
        user_id = str(uuid.uuid4())
        user_folder = _make_user_folder(uuid.UUID(user_id), folder.id)

        mock_db = AsyncMock()

        # Sequence of execute() calls:
        # 1. Select UserFolder to verify ownership → returns uf
        # 2. Count remaining UserFolder links after deletion → returns 0
        remaining_count_result = MagicMock()
        remaining_count_result.scalar.return_value = 0

        mock_db.execute = AsyncMock(side_effect=[
            _scalar_result(user_folder),      # ownership check
            remaining_count_result,            # remaining count
        ])
        mock_db.get = AsyncMock(return_value=folder)
        mock_db.delete = AsyncMock()
        mock_db.commit = AsyncMock()

        service = FolderService(mock_db)

        with patch("app.services.folder_service.asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread, \
             patch("app.services.folder_service.r2") as mock_r2:

            await service.delete_folder(str(folder.id), user_id)

            # asyncio.to_thread must have been called (awaited) with r2.delete_folder_images
            mock_to_thread.assert_awaited_once()
            call_args = mock_to_thread.call_args
            # First positional arg is the function to run in the thread
            assert call_args[0][0] is mock_r2.delete_folder_images
            # Second positional arg is the folder_id string
            assert call_args[0][1] == str(folder.id)

    @pytest.mark.asyncio
    async def test_non_last_user_delete_does_not_call_r2(self):
        """When other users are still linked to the folder, R2 objects must NOT be deleted
        — only the user's link (UserFolder row) is removed."""
        from app.services.folder_service import FolderService

        folder = make_folder(status=FolderStatus.READY)
        user_id = str(uuid.uuid4())
        user_folder = _make_user_folder(uuid.UUID(user_id), folder.id)

        mock_db = AsyncMock()

        remaining_count_result = MagicMock()
        remaining_count_result.scalar.return_value = 2  # other users still linked

        mock_db.execute = AsyncMock(side_effect=[
            _scalar_result(user_folder),
            remaining_count_result,
        ])
        mock_db.get = AsyncMock(return_value=folder)
        mock_db.delete = AsyncMock()
        mock_db.commit = AsyncMock()

        service = FolderService(mock_db)

        with patch("app.services.folder_service.asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread:
            await service.delete_folder(str(folder.id), user_id)
            mock_to_thread.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_anonymous_delete_is_noop(self):
        """Anonymous users (user_id=None) do not trigger any server-side deletion;
        the function returns immediately."""
        from app.services.folder_service import FolderService

        folder = make_folder()
        mock_db = AsyncMock()
        mock_db.get = AsyncMock(return_value=folder)
        mock_db.delete = AsyncMock()

        service = FolderService(mock_db)

        with patch("app.services.folder_service.asyncio.to_thread", new_callable=AsyncMock) as mock_to_thread:
            await service.delete_folder(str(folder.id), None)
            mock_to_thread.assert_not_awaited()
            mock_db.delete.assert_not_awaited()


# ---------------------------------------------------------------------------
# create_folder — image limit enforcement messages
# ---------------------------------------------------------------------------

class TestCreateFolderImageLimitMessages:
    """Tests that the correct user-facing error message is returned for image limit
    violations depending on the user's authentication state."""

    @pytest.mark.asyncio
    async def test_anonymous_user_exceeding_limit_says_sign_in(self):
        """An anonymous user who submits a folder with too many images receives an error
        message containing 'Sign in' (not 'Upgrade to Pro').

        Anonymous users cannot upgrade — the correct CTA is to sign in.
        """
        from app.services.folder_service import FolderService

        mock_db = AsyncMock()
        # No cached folder found
        no_folder_result = MagicMock()
        no_folder_result.scalar_one_or_none.return_value = None
        no_folder_result.scalars.return_value = MagicMock(all=MagicMock(return_value=[]))

        # Expired folders cleanup result
        expired_result = MagicMock()
        expired_result.scalars.return_value = MagicMock(all=MagicMock(return_value=[]))

        mock_db.execute = AsyncMock(side_effect=[
            no_folder_result,   # cache check (no existing folder)
            expired_result,     # expired folder cleanup
        ])
        mock_db.commit = AsyncMock()

        service = FolderService(mock_db)

        # 15 images > ANON_MAX_IMAGES_PER_FOLDER (10 in test settings)
        fake_images = [{"id": f"img_{i}", "name": f"img_{i}.jpg"} for i in range(15)]

        with patch("app.services.folder_service.drive") as mock_drive, \
             patch("app.services.folder_service.rate_limit") as mock_rate_limit, \
             patch("app.services.folder_service.settings") as mock_settings:

            mock_settings.ANON_MAX_IMAGES_PER_FOLDER = 10
            mock_settings.FREE_MAX_IMAGES_PER_FOLDER = 100
            mock_settings.PRO_MAX_IMAGES_PER_FOLDER = 1000
            mock_settings.ANON_MAX_FOLDERS_PER_WINDOW = 3
            mock_settings.FREE_MAX_FOLDERS_PER_WINDOW = 5
            mock_settings.FOLDER_RATE_WINDOW_HOURS = 24

            mock_drive.parse_folder_url.return_value = "FOLDER_ABC"
            mock_drive.get_folder_metadata = AsyncMock(return_value={"name": "Test Folder"})
            mock_drive.list_images = AsyncMock(return_value=fake_images)

            with pytest.raises(HTTPException) as exc_info:
                await service.create_folder(
                    "https://drive.google.com/drive/folders/FOLDER_ABC",
                    user_id=None,
                    client_ip="127.0.0.1",
                )

        assert exc_info.value.status_code == 403
        detail = exc_info.value.detail
        assert "Sign in" in detail, f"Expected 'Sign in' in detail, got: {detail!r}"
        assert "Upgrade to Pro" not in detail, (
            f"Anonymous limit message must not mention 'Upgrade to Pro', got: {detail!r}"
        )

    @pytest.mark.asyncio
    async def test_free_user_exceeding_limit_says_upgrade_to_pro(self):
        """A free-tier authenticated user who submits a folder with too many images
        receives an error message containing 'Upgrade to Pro' (not just 'Sign in').
        """
        from app.services.folder_service import FolderService

        user_id = str(uuid.uuid4())
        free_user = make_user(plan=PlanType.FREE)

        mock_db = AsyncMock()

        no_folder_result = MagicMock()
        no_folder_result.scalar_one_or_none.return_value = None
        no_folder_result.scalars.return_value = MagicMock(all=MagicMock(return_value=[]))

        expired_result = MagicMock()
        expired_result.scalars.return_value = MagicMock(all=MagicMock(return_value=[]))

        mock_db.execute = AsyncMock(side_effect=[
            no_folder_result,   # cache check
            expired_result,     # expired cleanup
        ])
        mock_db.commit = AsyncMock()

        service = FolderService(mock_db)

        # 150 images > FREE_MAX_IMAGES_PER_FOLDER (100 in test settings)
        fake_images = [{"id": f"img_{i}", "name": f"img_{i}.jpg"} for i in range(150)]

        with patch("app.services.folder_service.drive") as mock_drive, \
             patch("app.services.folder_service.rate_limit") as mock_rate_limit, \
             patch("app.services.folder_service.settings") as mock_settings, \
             patch("app.services.folder_service._get_google_token_for_user", new_callable=AsyncMock) as mock_google_token:

            mock_settings.ANON_MAX_IMAGES_PER_FOLDER = 10
            mock_settings.FREE_MAX_IMAGES_PER_FOLDER = 100
            mock_settings.PRO_MAX_IMAGES_PER_FOLDER = 1000
            mock_settings.ANON_MAX_FOLDERS_PER_WINDOW = 3
            mock_settings.FREE_MAX_FOLDERS_PER_WINDOW = 5
            mock_settings.FOLDER_RATE_WINDOW_HOURS = 24

            mock_google_token.return_value = (None, free_user)  # no OAuth token (public folder path)
            mock_drive.parse_folder_url.return_value = "FOLDER_FREE"
            mock_drive.get_folder_metadata = AsyncMock(return_value={"name": "Free Folder"})
            mock_drive.list_images = AsyncMock(return_value=fake_images)

            with pytest.raises(HTTPException) as exc_info:
                await service.create_folder(
                    "https://drive.google.com/drive/folders/FOLDER_FREE",
                    user_id=user_id,
                    client_ip="10.0.0.1",
                )

        assert exc_info.value.status_code == 403
        detail = exc_info.value.detail
        assert "Upgrade to Pro" in detail, (
            f"Expected 'Upgrade to Pro' in detail, got: {detail!r}"
        )
