"""
Tests for app/api/deps.py — specifically the _get_or_create_user helper.

Covers:
- Happy path: new user is created when none exists in the DB.
- Existing user: existing DB row is returned without a new insert.
- Race condition: IntegrityError on commit is caught, rolled back, and the
  already-existing user is re-fetched and returned without re-raising.
"""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch, call

import pytest
from sqlalchemy.exc import IntegrityError

from tests.conftest import make_user


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_scalar_result(value):
    """Return a MagicMock that mimics the object returned by session.execute()."""
    r = MagicMock()
    r.scalar_one_or_none.return_value = value
    r.scalar_one.return_value = value
    return r


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestGetOrCreateUser:
    """Unit tests for _get_or_create_user in app.api.deps."""

    @pytest.mark.asyncio
    async def test_new_user_created_returns_uuid_string(self, mock_db):
        """Happy path: when the DB has no existing user for a clerk_id, a new User
        is inserted and its UUID is returned as a string."""
        from app.api.deps import _get_or_create_user

        clerk_id = "clerk_new_user_001"
        expected_id = uuid.uuid4()

        # First execute (select) returns None — user doesn't exist yet
        mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))
        mock_db.add = MagicMock()
        mock_db.commit = AsyncMock()

        # Simulate SQLAlchemy populating the id field after INSERT+refresh
        async def fake_refresh(obj):
            obj.id = expected_id

        mock_db.refresh = AsyncMock(side_effect=fake_refresh)

        # Only patch httpx — do NOT patch User (select(User) would break with a MagicMock)
        with patch("app.api.deps.httpx.AsyncClient") as MockClient:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "email_addresses": [{"id": "em_1", "email_address": "new@example.com"}],
                "primary_email_address_id": "em_1",
                "first_name": "New",
                "last_name": "User",
            }
            mock_http = AsyncMock()
            mock_http.__aenter__ = AsyncMock(return_value=mock_http)
            mock_http.__aexit__ = AsyncMock(return_value=False)
            mock_http.get = AsyncMock(return_value=mock_response)
            MockClient.return_value = mock_http

            result = await _get_or_create_user(mock_db, clerk_id)

        # Returned value must be a UUID string matching the refreshed id
        assert isinstance(result, str)
        assert result == str(expected_id)
        uuid.UUID(result)

        # A user was added and committed
        mock_db.add.assert_called_once()
        mock_db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_existing_user_returned_without_insert(self, mock_db):
        """When the DB already has a matching user, no new User is inserted and the
        existing user's UUID string is returned."""
        from app.api.deps import _get_or_create_user

        existing_user = make_user(clerk_id="clerk_existing_001")
        existing_user.id = uuid.uuid4()

        # Execute (select) returns the existing user
        mock_db.execute = AsyncMock(return_value=_make_scalar_result(existing_user))
        mock_db.add = MagicMock()

        result = await _get_or_create_user(mock_db, "clerk_existing_001")

        assert result == str(existing_user.id)
        mock_db.add.assert_not_called()
        mock_db.commit.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_race_condition_integrity_error_rollback_and_refetch(self, mock_db):
        """Race condition path: two concurrent requests may both try to INSERT the same
        clerk_id. The second one hits IntegrityError on commit.

        Expected behaviour:
        - rollback() is called
        - The user is re-fetched via a second SELECT
        - That user's UUID is returned
        - No exception is propagated to the caller
        """
        from app.api.deps import _get_or_create_user

        clerk_id = "clerk_race_001"
        already_inserted_user = make_user(clerk_id=clerk_id)
        already_inserted_user.id = uuid.uuid4()

        # First execute returns None (no user yet)
        # Second execute (after rollback) returns the already-inserted user
        first_result = _make_scalar_result(None)
        second_result = _make_scalar_result(already_inserted_user)
        mock_db.execute = AsyncMock(side_effect=[first_result, second_result])

        # commit raises IntegrityError (simulating a unique constraint violation)
        mock_db.commit = AsyncMock(side_effect=IntegrityError(
            statement="INSERT INTO users ...",
            params={},
            orig=Exception("duplicate key"),
        ))

        # Only patch httpx — do NOT patch User (select(User) would break with a MagicMock)
        with patch("app.api.deps.httpx.AsyncClient") as MockClient:
            mock_response = MagicMock()
            mock_response.status_code = 404
            mock_http = AsyncMock()
            mock_http.__aenter__ = AsyncMock(return_value=mock_http)
            mock_http.__aexit__ = AsyncMock(return_value=False)
            mock_http.get = AsyncMock(return_value=mock_response)
            MockClient.return_value = mock_http

            result = await _get_or_create_user(mock_db, clerk_id)

        # No exception must propagate
        assert result == str(already_inserted_user.id)

        # rollback must have been called once
        mock_db.rollback.assert_awaited_once()

        # execute must have been called twice (initial select + re-fetch)
        assert mock_db.execute.await_count == 2

    @pytest.mark.asyncio
    async def test_clerk_fetch_failure_still_creates_user(self, mock_db):
        """If the Clerk API call to fetch user details fails, the user is still created
        with empty email and name rather than raising an exception."""
        from app.api.deps import _get_or_create_user

        clerk_id = "clerk_clerk_fail_001"

        mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))
        mock_db.add = MagicMock()
        mock_db.commit = AsyncMock()

        expected_id = uuid.uuid4()

        async def fake_refresh(obj):
            obj.id = expected_id

        mock_db.refresh = AsyncMock(side_effect=fake_refresh)

        # Only patch httpx — do NOT patch User (select(User) would break with a MagicMock)
        with patch("app.api.deps.httpx.AsyncClient") as MockClient:
            mock_http = AsyncMock()
            mock_http.__aenter__ = AsyncMock(return_value=mock_http)
            mock_http.__aexit__ = AsyncMock(return_value=False)
            mock_http.get = AsyncMock(side_effect=Exception("Network error"))
            MockClient.return_value = mock_http

            # Should NOT raise
            result = await _get_or_create_user(mock_db, clerk_id)

        assert isinstance(result, str)
        uuid.UUID(result)

        # User still created — with empty strings for email and name
        mock_db.add.assert_called_once()
        created_user = mock_db.add.call_args[0][0]
        assert created_user.clerk_id == clerk_id
        assert created_user.email == ""
        assert created_user.name == ""
        mock_db.commit.assert_awaited_once()
