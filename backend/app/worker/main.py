import logging

from arq.connections import RedisSettings
from arq.cron import cron
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.worker.tasks import cleanup_old_lemonsqueezy_events, cleanup_stale_anonymous_folders, downgrade_expired_subscriptions, index_folder

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
# httpx logs full request URLs at INFO, which includes the Google Drive API key
logging.getLogger("httpx").setLevel(logging.WARNING)


async def startup(ctx: dict) -> None:
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,
        pool_recycle=300,
    )
    ctx["engine"] = engine
    ctx["session_factory"] = async_sessionmaker(engine, expire_on_commit=False)


async def shutdown(ctx: dict) -> None:
    engine = ctx.get("engine")
    if engine:
        await engine.dispose()


def _cleanup_cron():
    if settings.CLEANUP_INTERVAL_MINUTES > 0:
        # e.g. CLEANUP_INTERVAL_MINUTES=5 → runs at :00, :05, :10 … every hour
        minutes = set(range(0, 60, settings.CLEANUP_INTERVAL_MINUTES))
        return cron(cleanup_stale_anonymous_folders, hour=None, minute=minutes, run_at_startup=True)
    return cron(cleanup_stale_anonymous_folders, hour=3, minute=0)  # daily at 03:00 UTC


def _downgrade_cron():
    if settings.DOWNGRADE_INTERVAL_MINUTES > 0:
        minutes = set(range(0, 60, settings.DOWNGRADE_INTERVAL_MINUTES))
        return cron(downgrade_expired_subscriptions, hour=None, minute=minutes, run_at_startup=True)
    return cron(downgrade_expired_subscriptions, hour=5, minute=0)  # daily at 05:00 UTC


class WorkerSettings:
    functions = [index_folder]
    cron_jobs = [
        _cleanup_cron(),
        cron(cleanup_old_lemonsqueezy_events, hour=4, minute=0),   # daily at 04:00 UTC
        _downgrade_cron(),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    job_timeout = 3600  # 1 hour — large folders need time
