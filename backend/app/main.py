import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.config import settings
from app.services import text_encoder

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    if not settings.CLERK_PUBLISHABLE_KEY:
        logger.warning(
            "CLERK_PUBLISHABLE_KEY is not set — azp JWT claim validation is disabled. "
            "Set this to your Clerk pk_live_... key in production."
        )
    if settings.SENTRY_DSN:
        import sentry_sdk

        sentry_sdk.init(dsn=settings.SENTRY_DSN, send_default_pii=False)
    # Load CLIP model in a background thread so /health responds immediately.
    # encode_text() will block on the internal lock until loading finishes.
    import asyncio
    asyncio.get_event_loop().run_in_executor(None, text_encoder.load)
    yield
    # Shutdown


def create_app() -> FastAPI:
    app = FastAPI(title="Imgsearch API", version="0.1.0", lifespan=lifespan)

    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.FRONTEND_URL.split(",") if o.strip()],
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    from app.api.router import api_router

    app.include_router(api_router)
    return app


app = create_app()
