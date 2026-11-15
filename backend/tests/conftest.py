"""
Shared pytest fixtures for the backend test suite.

Provides:
- mock_db: a fully mocked AsyncSession with pre-wired execute/get/add/commit/rollback/refresh/delete
- mock_settings: a Settings-like object with safe test defaults for all config fields
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.enums import FolderStatus, PlanType


# ---------------------------------------------------------------------------
# Mock DB session
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_db():
    """Return a fully mocked SQLAlchemy AsyncSession.

    All async methods are AsyncMock; scalar_one_or_none / scalar_one / scalars
    are available on the result proxy so callers can chain as normal code does.
    """
    session = AsyncMock()

    # Default execute result — tests override as needed
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    result.scalar_one.return_value = None
    result.scalar.return_value = 0
    result.scalars.return_value = MagicMock(all=MagicMock(return_value=[]))

    session.execute = AsyncMock(return_value=result)
    session.get = AsyncMock(return_value=None)
    session.add = MagicMock()
    session.delete = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.refresh = AsyncMock()

    return session


# ---------------------------------------------------------------------------
# Mock settings
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_settings():
    """Return a MagicMock that mirrors the Settings interface with safe test defaults."""
    s = MagicMock()
    s.CLERK_SECRET_KEY = "test_clerk_secret"
    s.CLERK_API_URL = "https://api.clerk.com/v1"
    s.CLERK_PUBLISHABLE_KEY = "pk_test_abc"
    s.LEMONSQUEEZY_API_KEY = "test_ls_api_key"
    s.LEMONSQUEEZY_WEBHOOK_SECRET = "test_ls_webhook_secret"
    s.LEMONSQUEEZY_STORE_ID = "12345"
    s.LEMONSQUEEZY_PRO_VARIANT_ID = "99999"
    s.LEMONSQUEEZY_SUCCESS_URL = "https://example.com/dashboard?upgraded=true"
    s.LEMONSQUEEZY_CANCEL_URL = "https://example.com/pricing"
    s.CHECKOUT_RATE_PER_HOUR = 10
    s.GOOGLE_API_KEY = "test_google_key"
    s.GOOGLE_OAUTH_TOKEN = ""
    s.REDIS_URL = "redis://localhost:6379"
    s.FRONTEND_URL = "https://example.com"  # non-localhost so dev token bypass is off
    s.ANON_MAX_IMAGES_PER_FOLDER = 10
    s.FREE_MAX_IMAGES_PER_FOLDER = 100
    s.PRO_MAX_IMAGES_PER_FOLDER = 1000
    s.ANON_MAX_FOLDERS_PER_WINDOW = 3
    s.FREE_MAX_FOLDERS_PER_WINDOW = 5
    s.FOLDER_RATE_WINDOW_HOURS = 24
    s.subscription_grace_period = MagicMock()
    from datetime import timedelta
    s.subscription_grace_period = timedelta(days=30)
    s.anon_folder_ttl = timedelta(days=3)
    return s


# ---------------------------------------------------------------------------
# Helper factories
# ---------------------------------------------------------------------------

def make_user(
    *,
    clerk_id: str = "clerk_test_123",
    email: str = "test@example.com",
    name: str = "Test User",
    plan: PlanType = PlanType.FREE,
    lemonsqueezy_subscription_id: str | None = None,
    lemonsqueezy_customer_id: str | None = None,
    pro_expires_at: datetime | None = None,
    pro_renews_at: datetime | None = None,
    stripe_subscription_id: str | None = None,
) -> MagicMock:
    """Create a MagicMock that behaves like a User ORM object."""
    user = MagicMock()
    user.id = uuid.uuid4()
    user.clerk_id = clerk_id
    user.email = email
    user.name = name
    user.plan = plan
    user.lemonsqueezy_subscription_id = lemonsqueezy_subscription_id
    user.lemonsqueezy_customer_id = lemonsqueezy_customer_id
    user.pro_expires_at = pro_expires_at
    user.pro_renews_at = pro_renews_at
    user.stripe_subscription_id = stripe_subscription_id
    return user


def make_folder(
    *,
    drive_folder_id: str = "abc123",
    name: str = "Test Folder",
    status: FolderStatus = FolderStatus.PENDING,
    is_public: bool = True,
    user_id: uuid.UUID | None = None,
    image_count: int = 5,
    images_processed: int = 0,
    expires_at: datetime | None = None,
) -> MagicMock:
    """Create a MagicMock that behaves like a Folder ORM object."""
    folder = MagicMock()
    folder.id = uuid.uuid4()
    folder.drive_folder_id = drive_folder_id
    folder.name = name
    folder.status = status
    folder.is_public = is_public
    folder.user_id = user_id
    folder.image_count = image_count
    folder.images_processed = images_processed
    folder.expires_at = expires_at
    folder.error_message = None
    folder.claim_token = uuid.uuid4()
    return folder
