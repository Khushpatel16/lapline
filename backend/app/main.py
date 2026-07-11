"""Lapline FastAPI application.

Wires together the data layer, caches, routers and the startup pre-warm. The
same app runs locally and on Railway/Render/Fly; configuration is environment
driven (see ``config.Settings``).
"""
from __future__ import annotations

import asyncio
import logging
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .cache.fastf1_cache import enable_fastf1_cache
from .cache.response_cache import get_response_cache
from .config import get_settings
from .db import init_database
from .prewarm import prewarm_cache
from .routers import admin, auth, live, meta, strategy, telemetry, workspaces

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("lapline")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    enable_fastf1_cache()
    get_response_cache()
    init_database()
    logger.info("Lapline starting (cache dir: %s)", settings.cache_dir)
    # Pre-warm in the background so startup is instant and the demo is warm.
    prewarm_task = asyncio.create_task(prewarm_cache())
    try:
        yield
    finally:
        prewarm_task.cancel()
        try:
            from .data.openf1_service import _client

            if _client is not None:
                await _client.aclose()
        except Exception:  # pragma: no cover
            pass


app = FastAPI(
    title="Lapline API",
    description=(
        "Race-decision intelligence, telemetry, strategy and simulation API. "
        "Unofficial and not affiliated with Formula 1. "
        "Data via FastF1, OpenF1 and Jolpica-F1."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or secrets.token_hex(8)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id[:64]
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    forwarded_proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    if forwarded_proto == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meta.router)
app.include_router(telemetry.router)
app.include_router(strategy.router)
app.include_router(live.router)
app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(admin.router)


@app.get("/api/health", tags=["meta"])
async def health() -> dict:
    """Liveness + lightweight readiness for deploy platforms and uptime checks."""
    settings = get_settings()
    cache_ok = False
    try:
        settings.response_cache_dir.mkdir(parents=True, exist_ok=True)
        probe = settings.response_cache_dir / ".healthwrite"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        cache_ok = True
    except OSError:
        cache_ok = False

    status = "ok" if cache_ok else "degraded"
    return {
        "status": status,
        "version": "1.0.0",
        "fastf1_cache": str(settings.fastf1_cache_dir),
        "response_cache_backend": "redis" if settings.redis_url else "disk",
        "cache_writable": cache_ok,
        "prewarm_enabled": settings.prewarm_enabled,
        "openf1_configured": True,
        "openf1_authenticated": bool(settings.openf1_api_key),
    }


@app.get("/", include_in_schema=False)
async def root() -> dict:
    return {
        "name": "Lapline API",
        "docs": "/docs",
        "health": "/api/health",
        "disclaimer": "Unofficial. Not affiliated with Formula 1. Data: FastF1, OpenF1, Jolpica-F1.",
    }
