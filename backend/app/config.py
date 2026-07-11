"""Application configuration.

All settings are environment-overridable so the same image runs locally and on
Railway/Render/Fly. The two cache locations (FastF1's own on-disk cache and our
computed-response cache) default to a persistent-volume-friendly path.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LAPLINE_", env_file=".env", extra="ignore")

    # --- Cache locations ---------------------------------------------------
    # On a deployed host, point CACHE_DIR at the mounted persistent volume.
    cache_dir: Path = Path("./.cache")
    # FastF1's raw on-disk cache (telemetry/laps blobs) lives in a subdir.
    fastf1_cache_subdir: str = "fastf1"
    # Our computed-response cache (JSON/parquet) lives in another subdir.
    response_cache_subdir: str = "responses"

    # Optional Redis backend for the response cache. When unset we use disk.
    redis_url: str | None = None

    # --- Durable product data ---------------------------------------------
    # SQLite keeps local development zero-config and works on a Railway volume.
    # Keep the path on a persistent mount in production (for example /data).
    database_path: Path = Path("./.data/lapline.db")

    # Default TTL (seconds) for computed responses. Historical race data never
    # changes, so this is generous; live endpoints bypass the cache entirely.
    response_cache_ttl: int = 60 * 60 * 24 * 14

    # --- Pre-warm ----------------------------------------------------------
    # On startup, warm the cache for the N most recent completed races so the
    # live demo never blocks on a cold FastF1 load.
    prewarm_enabled: bool = True
    prewarm_recent_races: int = 2
    # Force a specific season to warm; None auto-selects the current/last season.
    prewarm_year: int | None = None
    # Sessions to warm per event (qualifying tends to have the cleanest laps).
    prewarm_sessions: tuple[str, ...] = ("Q", "R")

    # --- OpenF1 (live) -----------------------------------------------------
    openf1_base_url: str = "https://api.openf1.org/v1"
    openf1_poll_interval: float = 4.0  # seconds between live polls
    openf1_timeout: float = 15.0
    # Anonymous OpenF1 access is intentionally paced to avoid burst 429s when
    # one snapshot fans out across several timing endpoints.
    openf1_request_spacing: float = 0.36
    # Optional OpenF1 API key for higher rate limits / genuine live access.
    openf1_api_key: str | None = None

    # --- Accounts / sessions ----------------------------------------------
    session_cookie_name: str = "lapline_session"
    session_ttl_hours: int = 24 * 14
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    cookie_domain: str | None = None
    # Optional one-time admin bootstrap. The password is never stored verbatim.
    admin_email: str | None = None
    admin_password: str | None = None
    admin_name: str = "Lapline Admin"

    # --- CORS --------------------------------------------------------------
    # Comma-separated list of allowed origins for the deployed frontend.
    # Keep credentialed requests origin-bound by default. Set this to the
    # deployed Vercel origin (or a comma-separated allowlist) in production.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- Misc --------------------------------------------------------------
    request_concurrency: int = 4  # max simultaneous heavy FastF1 loads

    @property
    def fastf1_cache_dir(self) -> Path:
        return self.cache_dir / self.fastf1_cache_subdir

    @property
    def response_cache_dir(self) -> Path:
        return self.cache_dir / self.response_cache_subdir

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if raw == "*":
            return ["*"]
        return [o.strip() for o in raw.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.fastf1_cache_dir.mkdir(parents=True, exist_ok=True)
    settings.response_cache_dir.mkdir(parents=True, exist_ok=True)
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    return settings
