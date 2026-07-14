"""Shared pytest fixtures. Disables prewarm and isolates the cache for CI."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

# Must be set before Settings is first constructed.
_TEST_CACHE = Path("/tmp/lapline-pytest-cache")
_TEST_DATABASE = _TEST_CACHE / "lapline-test.db"
os.environ["LAPLINE_PREWARM_ENABLED"] = "false"
os.environ["LAPLINE_CACHE_DIR"] = str(_TEST_CACHE)
os.environ["LAPLINE_DATABASE_PATH"] = str(_TEST_DATABASE)
os.environ["LAPLINE_CORS_ORIGINS"] = "http://localhost:5173"
os.environ["LAPLINE_ADMIN_EMAIL"] = ""
os.environ["LAPLINE_ADMIN_PASSWORD"] = ""


@pytest.fixture(autouse=True)
def _reset_settings_cache():
    from app.config import get_settings

    get_settings.cache_clear()
    _TEST_CACHE.mkdir(parents=True, exist_ok=True)
    _TEST_DATABASE.unlink(missing_ok=True)
    Path(f"{_TEST_DATABASE}-wal").unlink(missing_ok=True)
    Path(f"{_TEST_DATABASE}-shm").unlink(missing_ok=True)
    yield
    get_settings.cache_clear()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
