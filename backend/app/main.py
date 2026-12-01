from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import auth, chat, conversations, feedback, health, journal, language, mood, resources, safety, speech, tools
from app.core.config import get_settings
from app.core.errors import AppError, app_error_handler, http_error_handler, unhandled_error_handler
from app.core.logging import RequestIdMiddleware, configure_logging
from app.core.rate_limit import limiter
from app.db.session import init_db
from fastapi import HTTPException


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging(get_settings().log_level)
    await init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.secret_key in {"", "change-me-to-a-long-random-string"}:
        import logging

        logging.getLogger("sahaya").warning(
            "SECRET_KEY is the default placeholder. Set a long random SECRET_KEY in .env before sharing this machine."
        )
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Open-source multilingual Indian mental health support assistant. Not a diagnostic or emergency service.",
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(HTTPException, http_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(
            {
                settings.frontend_origin,
                "http://localhost:3001",
                "http://127.0.0.1:3001",
            }
        ),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["localhost", "127.0.0.1", "test", "testserver"]
        if settings.app_env == "production"
        else ["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(chat.router)
    app.include_router(conversations.router)
    app.include_router(language.router)
    app.include_router(safety.router)
    app.include_router(journal.router)
    app.include_router(mood.router)
    app.include_router(resources.router)
    app.include_router(tools.router)
    app.include_router(feedback.router)
    app.include_router(speech.router)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "microphone=(), camera=()"
        return response

    return app


app = create_app()
