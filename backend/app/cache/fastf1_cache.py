"""Enable FastF1's built-in on-disk cache.

This is the *raw* cache (timing/telemetry blobs downloaded from the F1 live
timing API and Jolpica). It must live on a persistent volume in production so a
restart doesn't trigger a slow, rate-limited cold reload.
"""
from __future__ import annotations

import logging

import fastf1

from ..config import get_settings

logger = logging.getLogger("lapline.cache")

_enabled = False


def enable_fastf1_cache() -> None:
    global _enabled
    if _enabled:
        return
    settings = get_settings()
    settings.fastf1_cache_dir.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(settings.fastf1_cache_dir))
    logger.info("FastF1 on-disk cache enabled at %s", settings.fastf1_cache_dir)
    _enabled = True
