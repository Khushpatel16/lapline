"""Standalone cache-warming CLI.

Run this to pre-populate the FastF1 + response caches for recent races, either
at image-build time (to bake a warm cache) or as a one-off after deploy.

    python -m scripts.warm_cache --year 2024 --races 2

It reuses the same warming logic the app runs on startup.
"""
from __future__ import annotations

import argparse
import asyncio
import logging

from app.config import get_settings
from app.prewarm import prewarm_cache

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def main() -> None:
    parser = argparse.ArgumentParser(description="Warm the Lapline caches.")
    parser.add_argument("--year", type=int, default=None, help="Season to warm (default: current/auto)")
    parser.add_argument("--races", type=int, default=2, help="Number of recent races to warm")
    args = parser.parse_args()

    settings = get_settings()
    settings.prewarm_enabled = True
    settings.prewarm_recent_races = args.races
    settings.prewarm_year = args.year  # None => auto-select current/last season

    asyncio.run(prewarm_cache())


if __name__ == "__main__":
    main()
