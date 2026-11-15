from datetime import timedelta

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def fix_db_scheme(cls, v: str) -> str:
        # Railway injects postgresql:// but asyncpg requires postgresql+asyncpg://
        if isinstance(v, str) and v.startswith("postgresql://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    MODAL_CLIP_URL: str = ""    # Modal web endpoint URL for CLIP embeddings
    MODAL_CLIP_SECRET: str = ""  # Shared secret to authenticate calls to the Modal endpoint
    GOOGLE_API_KEY: str = ""
    GOOGLE_OAUTH_TOKEN: str = ""  # Dev-only fallback OAuth token. Only active when IS_DEV=true.
    IS_DEV: bool = False  # Set to true for local development only — enables GOOGLE_OAUTH_TOKEN fallback

    @field_validator("GOOGLE_OAUTH_TOKEN", mode="before")
    @classmethod
    def strip_oauth_token(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v
    CLERK_SECRET_KEY: str = ""
    CLERK_PUBLISHABLE_KEY: str = ""  # e.g. pk_test_... or pk_live_... — used to validate azp JWT claim
    CLERK_API_URL: str = "https://api.clerk.com/v1"

    R2_ACCOUNT_ID: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET_NAME: str = ""

    # Per-folder image limits (adjustable for testing)
    ANON_MAX_IMAGES_PER_FOLDER: int = 100
    FREE_MAX_IMAGES_PER_FOLDER: int = 100
    PRO_MAX_IMAGES_PER_FOLDER: int = 1000
    MAX_MAX_IMAGES_PER_FOLDER: int = 0         # 0 = no limit enforced

    # Rolling-window folder caps (0 = no limit enforced)
    ANON_MAX_FOLDERS_PER_WINDOW: int = 3
    FREE_MAX_FOLDERS_PER_WINDOW: int = 3       # same as anon
    PRO_MAX_FOLDERS_PER_WINDOW: int = 10       # 10 folders per day
    MAX_MAX_FOLDERS_PER_WINDOW: int = 0        # 0 = no limit enforced
    FOLDER_RATE_WINDOW_HOURS: int = 24  # set to 1 in .env to test within 1 hour

    # Anonymous folder TTL (set ANON_FOLDER_TTL_MINUTES > 0 to override days for local testing)
    ANON_FOLDER_TTL_DAYS: int = 3
    ANON_FOLDER_TTL_MINUTES: int = 0  # >0 overrides days; e.g. set to 5 for quick testing

    # Cleanup job schedule (0 = daily at 03:00 UTC; >0 = every N minutes, for local testing)
    CLEANUP_INTERVAL_MINUTES: int = 0
    # Downgrade job schedule (0 = daily at 05:00 UTC; >0 = every N minutes, for local testing)
    DOWNGRADE_INTERVAL_MINUTES: int = 0

    @property
    def anon_folder_ttl(self) -> timedelta:
        if self.ANON_FOLDER_TTL_MINUTES > 0:
            return timedelta(minutes=self.ANON_FOLDER_TTL_MINUTES)
        return timedelta(days=self.ANON_FOLDER_TTL_DAYS)

    # Per-minute rate limits for search and status polling
    SEARCH_RATE_PER_MINUTE: int = 60         # max search requests per 60s per user/IP
    FOLDER_SEARCH_RATE_PER_MINUTE: int = 500 # max search requests per 60s across all users per folder
    STATUS_RATE_PER_MINUTE: int = 120        # max status polls per 60s per user/IP
    REINDEX_RATE_PER_HOUR: int = 10          # max reindex/resume requests per hour per user/IP

    # Per-hour rate limits for payment endpoints
    CHECKOUT_RATE_PER_HOUR: int = 10   # max checkout/cancel attempts per user per hour

    # LemonSqueezy
    LEMONSQUEEZY_API_KEY: str = ""           # Bearer token from LS dashboard → API
    LEMONSQUEEZY_WEBHOOK_SECRET: str = ""    # Signing secret for HMAC-SHA256 verification
    LEMONSQUEEZY_STORE_ID: str = ""          # LS store ID
    LEMONSQUEEZY_PRO_VARIANT_ID: str = ""    # Product variant ID for the Pro monthly plan
    LEMONSQUEEZY_SUCCESS_URL: str = ""       # e.g. https://imgsearch.online/dashboard?upgraded=true
    LEMONSQUEEZY_CANCEL_URL: str = ""        # e.g. https://imgsearch.online/pricing

    # Subscription grace period after cancellation (default 30 days; set to e.g. 5 for quick local testing)
    SUBSCRIPTION_GRACE_PERIOD_MINUTES: int = 43200  # 43200 min = 30 days

    @property
    def subscription_grace_period(self) -> timedelta:
        return timedelta(minutes=self.SUBSCRIPTION_GRACE_PERIOD_MINUTES)

    LOG_LEVEL: str = "INFO"  # Set to WARNING in production to silence per-image lines

    SENTRY_DSN: str = ""
    FRONTEND_URL: str = "http://localhost:3000"

    R2_ENDPOINT_URL: str = ""  # Optional override for R2 endpoint URL

    @property
    def r2_endpoint_url(self) -> str:
        return (
            self.R2_ENDPOINT_URL
            or f"https://{self.R2_ACCOUNT_ID}.r2.cloudflarestorage.com"
        )

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
