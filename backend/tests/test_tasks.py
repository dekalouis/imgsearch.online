"""
Tests for app/worker/tasks.py — index_folder background task.

Covers:
- All images succeed → folder.status = FolderStatus.READY
- Some images fail → folder.status = FolderStatus.PARTIAL
- All images fail → folder.status = FolderStatus.PARTIAL
- _process_image success: verifies sa_update(Folder).values(images_processed=...) is
  executed on the session (atomic server-side counter increment).

All external calls are mocked: drive.list_images, drive.download_image,
imaging.resize_image, imaging.make_thumbnail, r2.upload_image_async,
clip.get_image_embedding, and the DB session factory.
"""

import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch, call

import pytest

from app.models.enums import FolderStatus
from tests.conftest import make_folder


# ---------------------------------------------------------------------------
# Session factory helpers
# ---------------------------------------------------------------------------

def _make_session_factory(folder_obj):
    """Return an async context manager factory that yields a mock session.

    The session's get() always returns folder_obj so the worker can read/update it.
    """
    session = AsyncMock()
    session.get = AsyncMock(return_value=folder_obj)
    session.execute = AsyncMock(return_value=_scalar_result_ids([]))
    session.commit = AsyncMock()
    session.add = MagicMock()

    @asynccontextmanager
    async def factory():
        yield session

    return factory, session


def _scalar_result_ids(ids: list):
    """Return a mock execute result whose scalars().all() yields the given id list."""
    r = MagicMock()
    r.scalars.return_value = MagicMock(all=MagicMock(return_value=ids))
    r.rowcount = 1
    return r


def _make_multi_session_factory(session_sequence: list):
    """Return a session factory that yields sessions from the provided sequence in order.

    Useful when multiple async with session_factory() blocks need different mock state.
    """
    call_count = [0]

    @asynccontextmanager
    async def factory():
        idx = min(call_count[0], len(session_sequence) - 1)
        call_count[0] += 1
        yield session_sequence[idx]

    return factory


def _make_session(folder_obj, existing_ids=None):
    """Build a reusable mock session."""
    session = AsyncMock()
    session.get = AsyncMock(return_value=folder_obj)
    session.execute = AsyncMock(return_value=_scalar_result_ids(existing_ids or []))
    session.commit = AsyncMock()
    session.add = MagicMock()
    return session


# ---------------------------------------------------------------------------
# index_folder — status outcomes
# ---------------------------------------------------------------------------

class TestIndexFolderStatus:
    """Tests for the index_folder task's final folder status calculation."""

    @pytest.mark.asyncio
    async def test_all_images_succeed_status_is_ready(self):
        """When every image processes successfully, the folder status is set to READY."""
        from app.worker.tasks import index_folder

        folder = make_folder(drive_folder_id="folder_ok", status=FolderStatus.PENDING)
        folder.user_id = None  # anonymous folder, no Clerk token needed

        images = [
            {"id": f"img_{i}", "name": f"img_{i}.jpg", "mimeType": "image/jpeg", "size": "1024"}
            for i in range(3)
        ]

        sessions = [_make_session(folder) for _ in range(10)]
        # Session that checks existing embeddings returns empty set
        sessions[2].execute = AsyncMock(return_value=_scalar_result_ids([]))
        factory = _make_multi_session_factory(sessions)

        ctx = {"session_factory": factory}

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2, \
             patch("app.worker.tasks.clip") as mock_clip, \
             patch("app.worker.tasks.pg_insert") as mock_pg_insert:

            mock_drive.list_images = AsyncMock(return_value=images)
            mock_drive.download_image = AsyncMock(return_value=b"fake_image_bytes")
            mock_imaging.resize_image = MagicMock(return_value=(b"resized", 800, 600))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            mock_r2.upload_image_async = AsyncMock(return_value=None)
            mock_clip.get_image_embedding = AsyncMock(return_value=[0.1] * 512)

            # Mock the pg_insert chain so execute doesn't fail
            mock_stmt = MagicMock()
            mock_stmt.on_conflict_do_nothing.return_value = mock_stmt
            mock_pg_insert.return_value = mock_stmt

            await index_folder(ctx, str(folder.id))

        # The last session to touch folder.status must have set it to READY
        assert folder.status == FolderStatus.READY

    @pytest.mark.asyncio
    async def test_some_images_fail_status_is_partial(self):
        """When at least one image fails but at least one succeeds, the folder status
        is set to PARTIAL."""
        from app.worker.tasks import index_folder

        folder = make_folder(drive_folder_id="folder_partial", status=FolderStatus.PENDING)
        folder.user_id = None

        images = [
            {"id": "img_good", "name": "good.jpg", "mimeType": "image/jpeg", "size": "1024"},
            {"id": "img_bad", "name": "bad.jpg", "mimeType": "image/jpeg", "size": "1024"},
        ]

        sessions = [_make_session(folder) for _ in range(10)]
        sessions[2].execute = AsyncMock(return_value=_scalar_result_ids([]))
        factory = _make_multi_session_factory(sessions)

        ctx = {"session_factory": factory}

        call_count = [0]

        async def alternating_download(file_id, client, oauth_token=None):
            call_count[0] += 1
            if call_count[0] % 2 == 0:
                raise RuntimeError("Simulated download failure")
            return b"fake_image_bytes"

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2, \
             patch("app.worker.tasks.clip") as mock_clip, \
             patch("app.worker.tasks.pg_insert") as mock_pg_insert:

            mock_drive.list_images = AsyncMock(return_value=images)
            mock_drive.download_image = AsyncMock(side_effect=alternating_download)
            mock_imaging.resize_image = MagicMock(return_value=(b"resized", 800, 600))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            mock_r2.upload_image_async = AsyncMock(return_value=None)
            mock_clip.get_image_embedding = AsyncMock(return_value=[0.1] * 512)

            mock_stmt = MagicMock()
            mock_stmt.on_conflict_do_nothing.return_value = mock_stmt
            mock_pg_insert.return_value = mock_stmt

            await index_folder(ctx, str(folder.id))

        assert folder.status == FolderStatus.PARTIAL

    @pytest.mark.asyncio
    async def test_all_images_fail_status_is_partial(self):
        """When every image fails to process, the folder status is still PARTIAL
        (not ERROR — ERROR is reserved for fatal exceptions in list_images etc.)."""
        from app.worker.tasks import index_folder

        folder = make_folder(drive_folder_id="folder_all_fail", status=FolderStatus.PENDING)
        folder.user_id = None

        images = [
            {"id": f"img_{i}", "name": f"img_{i}.jpg", "mimeType": "image/jpeg", "size": "1024"}
            for i in range(2)
        ]

        sessions = [_make_session(folder) for _ in range(10)]
        sessions[2].execute = AsyncMock(return_value=_scalar_result_ids([]))
        factory = _make_multi_session_factory(sessions)

        ctx = {"session_factory": factory}

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2, \
             patch("app.worker.tasks.clip") as mock_clip, \
             patch("app.worker.tasks.pg_insert") as mock_pg_insert:

            mock_drive.list_images = AsyncMock(return_value=images)
            # Every download fails
            mock_drive.download_image = AsyncMock(
                side_effect=RuntimeError("All downloads failed")
            )
            mock_imaging.resize_image = MagicMock(return_value=(b"resized", 800, 600))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            mock_r2.upload_image_async = AsyncMock(return_value=None)
            mock_clip.get_image_embedding = AsyncMock(return_value=[0.1] * 512)
            mock_pg_insert.return_value = MagicMock()

            await index_folder(ctx, str(folder.id))

        # All failed → PARTIAL (not ERROR, since list_images succeeded)
        assert folder.status == FolderStatus.PARTIAL

    @pytest.mark.asyncio
    async def test_list_images_failure_sets_error_status(self):
        """When drive.list_images raises an exception, the folder status is set to ERROR
        and error_message is populated."""
        from app.worker.tasks import index_folder

        folder = make_folder(drive_folder_id="folder_error", status=FolderStatus.PENDING)
        folder.user_id = None

        sessions = [_make_session(folder) for _ in range(5)]
        factory = _make_multi_session_factory(sessions)

        ctx = {"session_factory": factory}

        with patch("app.worker.tasks.drive") as mock_drive:
            mock_drive.list_images = AsyncMock(
                side_effect=Exception("Drive API unavailable")
            )

            await index_folder(ctx, str(folder.id))

        assert folder.status == FolderStatus.ERROR
        assert folder.error_message is not None
        assert "Exception" in folder.error_message

    @pytest.mark.asyncio
    async def test_folder_not_found_returns_without_error(self):
        """If the folder doesn't exist in the DB at the start, the task exits silently."""
        from app.worker.tasks import index_folder

        session = AsyncMock()
        session.get = AsyncMock(return_value=None)  # folder not found
        session.commit = AsyncMock()

        @asynccontextmanager
        async def factory():
            yield session

        ctx = {"session_factory": factory}

        # Should not raise
        await index_folder(ctx, str(uuid.uuid4()))


# ---------------------------------------------------------------------------
# _process_image — DB update verification
# ---------------------------------------------------------------------------

class TestProcessImage:
    """Tests for the _process_image helper."""

    @pytest.mark.asyncio
    async def test_success_executes_folder_images_processed_update(self):
        """On a successful image process, the session executes an sa_update(Folder)
        statement that increments images_processed server-side (atomic increment).

        We verify that:
        1. session.execute is called (the update statement is sent)
        2. session.commit is called after the update
        """
        from app.worker.tasks import _process_image

        folder = make_folder()
        folder_id = str(folder.id)

        execute_result = MagicMock()
        execute_result.rowcount = 1

        process_session = AsyncMock()
        process_session.get = AsyncMock(return_value=folder)
        process_session.execute = AsyncMock(return_value=execute_result)
        process_session.commit = AsyncMock()

        @asynccontextmanager
        async def session_factory():
            yield process_session

        sem = asyncio.Semaphore(1)
        file_info = {
            "id": "file_abc",
            "name": "photo.jpg",
            "mimeType": "image/jpeg",
            "size": "2048",
        }
        http_client = AsyncMock()

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2, \
             patch("app.worker.tasks.clip") as mock_clip, \
             patch("app.worker.tasks.pg_insert") as mock_pg_insert, \
             patch("app.worker.tasks.sa_update") as mock_sa_update:

            mock_drive.download_image = AsyncMock(return_value=b"image_bytes")
            mock_imaging.resize_image = MagicMock(return_value=(b"preview", 1024, 768))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            mock_r2.upload_image_async = AsyncMock(return_value=None)
            mock_r2.delete_image_async = AsyncMock(return_value=None)
            mock_clip.get_image_embedding = AsyncMock(return_value=[0.0] * 512)

            # Chain the pg_insert mock
            mock_insert_stmt = MagicMock()
            mock_insert_stmt.on_conflict_do_nothing.return_value = mock_insert_stmt
            mock_pg_insert.return_value = mock_insert_stmt

            # Chain the sa_update mock
            mock_update_stmt = MagicMock()
            mock_update_where = MagicMock()
            mock_update_values = MagicMock()
            mock_sa_update.return_value = mock_update_stmt
            mock_update_stmt.where.return_value = mock_update_where
            mock_update_where.values.return_value = mock_update_values

            result = await _process_image(
                sem,
                file_info,
                folder_id,
                session_factory,
                http_client,
                index=1,
                total=1,
            )

        assert result is True

        # sa_update(Folder) must have been called to build the increment statement
        mock_sa_update.assert_called()
        call_args = mock_sa_update.call_args[0]
        from app.models.folder import Folder
        assert call_args[0] is Folder

        # The session must have executed the update and committed
        assert process_session.execute.await_count >= 2  # insert + update
        process_session.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_download_failure_returns_false(self):
        """If downloading the image raises an exception, _process_image returns False
        without propagating the exception."""
        from app.worker.tasks import _process_image

        folder = make_folder()
        folder_id = str(folder.id)

        check_session = AsyncMock()
        check_session.get = AsyncMock(return_value=folder)

        @asynccontextmanager
        async def session_factory():
            yield check_session

        sem = asyncio.Semaphore(1)
        file_info = {
            "id": "file_fail",
            "name": "bad.jpg",
            "mimeType": "image/jpeg",
            "size": "512",
        }
        http_client = AsyncMock()

        with patch("app.worker.tasks.drive") as mock_drive:
            mock_drive.download_image = AsyncMock(
                side_effect=RuntimeError("Simulated download error")
            )

            result = await _process_image(
                sem,
                file_info,
                folder_id,
                session_factory,
                http_client,
                index=1,
                total=1,
            )

        assert result is False

    @pytest.mark.asyncio
    async def test_clip_failure_cleans_up_r2_objects(self):
        """When CLIP fails after R2 upload, both R2 objects are deleted to avoid orphans."""
        from app.worker.tasks import _process_image

        folder = make_folder()
        folder_id = str(folder.id)

        session = AsyncMock()
        session.get = AsyncMock(return_value=folder)
        session.execute = AsyncMock()
        session.commit = AsyncMock()

        @asynccontextmanager
        async def session_factory():
            yield session

        sem = asyncio.Semaphore(1)
        file_info = {"id": "file_abc", "name": "photo.jpg", "mimeType": "image/jpeg", "size": "2048"}

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2, \
             patch("app.worker.tasks.clip") as mock_clip:

            mock_drive.download_image = AsyncMock(return_value=b"image_bytes")
            mock_imaging.resize_image = MagicMock(return_value=(b"preview", 1024, 768))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            mock_r2.upload_image_async = AsyncMock(return_value=None)
            mock_r2.delete_image_async = AsyncMock(return_value=None)
            mock_clip.get_image_embedding = AsyncMock(side_effect=RuntimeError("CLIP failed"))

            result = await _process_image(sem, file_info, folder_id, session_factory, AsyncMock(), index=1, total=1)

        assert result is False
        assert mock_r2.delete_image_async.await_count == 2
        deleted_keys = {c.args[0] for c in mock_r2.delete_image_async.await_args_list}
        assert f"folders/{folder_id}/file_abc_preview.webp" in deleted_keys
        assert f"folders/{folder_id}/file_abc_thumb.webp" in deleted_keys

    @pytest.mark.asyncio
    async def test_download_failure_does_not_clean_up_r2(self):
        """When failure happens before R2 upload (download step), delete_image_async is not called."""
        from app.worker.tasks import _process_image

        folder = make_folder()
        folder_id = str(folder.id)

        session = AsyncMock()
        session.get = AsyncMock(return_value=folder)

        @asynccontextmanager
        async def session_factory():
            yield session

        sem = asyncio.Semaphore(1)
        file_info = {"id": "file_abc", "name": "photo.jpg", "mimeType": "image/jpeg", "size": "2048"}

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.r2") as mock_r2:

            mock_drive.download_image = AsyncMock(side_effect=RuntimeError("download failed"))
            mock_r2.delete_image_async = AsyncMock()

            result = await _process_image(sem, file_info, folder_id, session_factory, AsyncMock(), index=1, total=1)

        assert result is False
        mock_r2.delete_image_async.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_partial_r2_upload_cleans_up_succeeded_key(self):
        """If the second R2 upload fails, the first (already uploaded) key is deleted."""
        from app.worker.tasks import _process_image

        folder = make_folder()
        folder_id = str(folder.id)

        session = AsyncMock()
        session.get = AsyncMock(return_value=folder)

        @asynccontextmanager
        async def session_factory():
            yield session

        sem = asyncio.Semaphore(1)
        file_info = {"id": "file_abc", "name": "photo.jpg", "mimeType": "image/jpeg", "size": "2048"}

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2:

            mock_drive.download_image = AsyncMock(return_value=b"image_bytes")
            mock_imaging.resize_image = MagicMock(return_value=(b"preview", 1024, 768))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            # Preview upload succeeds, thumb upload fails
            mock_r2.upload_image_async = AsyncMock(
                side_effect=[None, RuntimeError("thumb upload failed")]
            )
            mock_r2.delete_image_async = AsyncMock(return_value=None)

            result = await _process_image(sem, file_info, folder_id, session_factory, AsyncMock(), index=1, total=1)

        assert result is False
        # Only the preview key was uploaded — only it should be deleted
        mock_r2.delete_image_async.assert_awaited_once_with(
            f"folders/{folder_id}/file_abc_preview.webp"
        )

    @pytest.mark.asyncio
    async def test_conflict_insert_does_not_increment_and_cleans_up_r2(self):
        """When pg_insert returns rowcount=0 (conflict), images_processed is not incremented
        and the freshly uploaded R2 objects are deleted to avoid orphans."""
        from app.worker.tasks import _process_image

        folder = make_folder()
        folder_id = str(folder.id)

        insert_result = MagicMock()
        insert_result.rowcount = 0

        session = AsyncMock()
        session.get = AsyncMock(return_value=folder)
        session.execute = AsyncMock(return_value=insert_result)
        session.commit = AsyncMock()

        @asynccontextmanager
        async def session_factory():
            yield session

        sem = asyncio.Semaphore(1)
        file_info = {"id": "file_abc", "name": "photo.jpg", "mimeType": "image/jpeg", "size": "2048"}

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2, \
             patch("app.worker.tasks.clip") as mock_clip, \
             patch("app.worker.tasks.pg_insert") as mock_pg_insert, \
             patch("app.worker.tasks.sa_update") as mock_sa_update:

            mock_drive.download_image = AsyncMock(return_value=b"image_bytes")
            mock_imaging.resize_image = MagicMock(return_value=(b"preview", 1024, 768))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            mock_r2.upload_image_async = AsyncMock(return_value=None)
            mock_r2.delete_image_async = AsyncMock(return_value=None)
            mock_clip.get_image_embedding = AsyncMock(return_value=[0.1] * 512)
            mock_insert_stmt = MagicMock()
            mock_insert_stmt.on_conflict_do_nothing.return_value = mock_insert_stmt
            mock_pg_insert.return_value = mock_insert_stmt

            result = await _process_image(sem, file_info, folder_id, session_factory, AsyncMock(), index=1, total=1)

        assert result is True
        mock_sa_update.assert_not_called()
        # Both uploaded R2 objects must be cleaned up
        assert mock_r2.delete_image_async.await_count == 2
        deleted_keys = {c.args[0] for c in mock_r2.delete_image_async.await_args_list}
        assert f"folders/{folder_id}/file_abc_preview.webp" in deleted_keys
        assert f"folders/{folder_id}/file_abc_thumb.webp" in deleted_keys

    @pytest.mark.asyncio
    async def test_new_insert_increments_images_processed(self):
        """When pg_insert returns rowcount=1 (new row), images_processed is incremented."""
        from app.worker.tasks import _process_image

        folder = make_folder()
        folder_id = str(folder.id)

        insert_result = MagicMock()
        insert_result.rowcount = 1

        session = AsyncMock()
        session.get = AsyncMock(return_value=folder)
        session.execute = AsyncMock(return_value=insert_result)
        session.commit = AsyncMock()

        @asynccontextmanager
        async def session_factory():
            yield session

        sem = asyncio.Semaphore(1)
        file_info = {"id": "file_abc", "name": "photo.jpg", "mimeType": "image/jpeg", "size": "2048"}

        with patch("app.worker.tasks.drive") as mock_drive, \
             patch("app.worker.tasks.imaging") as mock_imaging, \
             patch("app.worker.tasks.r2") as mock_r2, \
             patch("app.worker.tasks.clip") as mock_clip, \
             patch("app.worker.tasks.pg_insert") as mock_pg_insert, \
             patch("app.worker.tasks.sa_update") as mock_sa_update:

            mock_drive.download_image = AsyncMock(return_value=b"image_bytes")
            mock_imaging.resize_image = MagicMock(return_value=(b"preview", 1024, 768))
            mock_imaging.make_thumbnail = MagicMock(return_value=b"thumb")
            mock_r2.upload_image_async = AsyncMock(return_value=None)
            mock_clip.get_image_embedding = AsyncMock(return_value=[0.1] * 512)
            mock_insert_stmt = MagicMock()
            mock_insert_stmt.on_conflict_do_nothing.return_value = mock_insert_stmt
            mock_pg_insert.return_value = mock_insert_stmt
            mock_update_stmt = MagicMock()
            mock_sa_update.return_value = mock_update_stmt
            mock_update_stmt.where.return_value = mock_update_stmt
            mock_update_stmt.values.return_value = mock_update_stmt

            result = await _process_image(sem, file_info, folder_id, session_factory, AsyncMock(), index=1, total=1)

        assert result is True
        mock_sa_update.assert_called_once()

    @pytest.mark.asyncio
    async def test_folder_deleted_during_processing_returns_false(self):
        """If the folder is deleted while _process_image is running (session.get returns
        None in the early-abort check), the function returns False immediately."""
        from app.worker.tasks import _process_image

        folder_id = str(uuid.uuid4())

        abort_session = AsyncMock()
        abort_session.get = AsyncMock(return_value=None)  # folder gone

        @asynccontextmanager
        async def session_factory():
            yield abort_session

        sem = asyncio.Semaphore(1)
        file_info = {
            "id": "file_orphan",
            "name": "orphan.jpg",
            "mimeType": "image/jpeg",
            "size": "512",
        }
        http_client = AsyncMock()

        with patch("app.worker.tasks.drive") as mock_drive:
            mock_drive.download_image = AsyncMock(return_value=b"bytes")

            result = await _process_image(
                sem,
                file_info,
                folder_id,
                session_factory,
                http_client,
            )

        assert result is False
        # download should NOT have been called — we aborted before it
        mock_drive.download_image.assert_not_awaited()
