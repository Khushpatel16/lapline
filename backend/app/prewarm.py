"""Cache pre-warming.

On startup we warm the cache for the most recent completed race(s) so the live
demo never blocks on a cold FastF1 load. This runs as a background task — it
never blocks app startup and any failure (offline, rate-limited) is logged and
swallowed.

Warmed per recent event:
  * Qualifying session with telemetry (heavy blob) → fast head-to-head compares.
  * Race session + stint analysis + fitted strategy model → fast strategy views.
"""
from __future__ import annotations

import datetime as dt
import logging

from fastapi.concurrency import run_in_threadpool

from .cache.response_cache import get_response_cache, make_key
from .config import get_settings
from .data import fastf1_service as ff1
from .data import strategy_service as strat

logger = logging.getLogger("lapline.prewarm")


def _recent_completed_events(year: int, limit: int) -> list[str]:
    today = dt.date.today()
    try:
        events = ff1.list_events(year)
    except Exception as exc:
        logger.warning("prewarm: could not list events for %s: %s", year, exc)
        return []
    past = [
        e
        for e in events
        if e.event_date and dt.date.fromisoformat(e.event_date) <= today and e.f1_api_support
    ]
    past.sort(key=lambda e: e.event_date or "")
    return [e.event_name for e in past[-limit:]]


async def prewarm_cache() -> None:
    settings = get_settings()
    if not settings.prewarm_enabled:
        logger.info("prewarm disabled")
        return

    cache = get_response_cache()
    year = settings.prewarm_year or dt.date.today().year
    events = await run_in_threadpool(
        _recent_completed_events, year, settings.prewarm_recent_races
    )
    # If the new season hasn't started, fall back to last year.
    if not events and settings.prewarm_year is None:
        events = await run_in_threadpool(
            _recent_completed_events, year - 1, settings.prewarm_recent_races
        )
        year = year - 1

    if not events:
        logger.warning("prewarm: no completed events found; skipping")
        return

    logger.info("prewarm: warming %s (events: %s)", year, events)
    for event in events:
        for code in settings.prewarm_sessions:
            try:
                with_tel = code in ("Q", "SQ")
                meta = await run_in_threadpool(
                    ff1.get_session_meta, year, event, code
                )
                cache.set(
                    make_key("session_meta", year=year, event=event, session=code),
                    meta.model_dump(),
                )
                if with_tel:
                    # Warm the heavy telemetry blob so the first compare is fast.
                    await run_in_threadpool(
                        ff1.get_loaded_session,
                        year,
                        event,
                        code,
                        telemetry=True,
                    )
                if code == "R":
                    stints = await run_in_threadpool(
                        strat.get_stint_analysis, year, event, code
                    )
                    cache.set(
                        make_key("stints", year=year, event=event, session=code), stints
                    )
                logger.info("prewarm: warmed %s %s %s", year, event, code)
            except Exception as exc:
                logger.warning("prewarm: failed %s %s %s: %s", year, event, code, exc)
    logger.info("prewarm: done")
