"""Navigation endpoints: seasons → events → sessions → drivers."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool

from ..cache.response_cache import get_response_cache, make_key
from ..data import fastf1_service as ff1
from ..models.common import (
    EventSummary,
    SessionMeta,
    SessionResultsResponse,
    SessionSectorResponse,
    SessionSummary,
)

router = APIRouter(prefix="/api", tags=["meta"])

# FastF1's Jolpica-backed schedule starts in 1950; telemetry only from ~2018.
_MIN_YEAR = 2018


@router.get("/seasons", response_model=list[int])
async def seasons() -> list[int]:
    """Years with full FastF1 timing/telemetry support, newest first."""
    current = dt.date.today().year
    return list(range(current, _MIN_YEAR - 1, -1))


@router.get("/events", response_model=list[EventSummary])
async def events(year: int = Query(..., ge=1950, le=2100)) -> list[EventSummary]:
    cache = get_response_cache()
    key = make_key("events", year=year)

    async def compute():
        try:
            result = await run_in_threadpool(ff1.list_events, year)
        except Exception as exc:  # pragma: no cover - upstream/network failure
            raise HTTPException(502, f"Failed to load events for {year}: {exc}") from exc
        return [e.model_dump() for e in result]

    # Current-season schedule can change; cache it only briefly.
    ttl = 3600 if year >= dt.date.today().year else None
    return await cache.get_or_compute(key, compute, ttl=ttl)


@router.get("/events/{year}/{event}/sessions", response_model=list[SessionSummary])
async def sessions(year: int, event: str) -> list[SessionSummary]:
    cache = get_response_cache()
    key = make_key("sessions", year=year, event=event)

    async def compute():
        try:
            result = await run_in_threadpool(ff1.list_sessions, year, event)
        except Exception as exc:
            raise HTTPException(502, f"Failed to load sessions: {exc}") from exc
        return [s.model_dump() for s in result]

    return await cache.get_or_compute(key, compute)


@router.get("/session/{year}/{event}/{session_code}", response_model=SessionMeta)
async def session_meta(year: int, event: str, session_code: str) -> SessionMeta:
    cache = get_response_cache()
    key = make_key("session_meta", year=year, event=event, session=session_code)

    async def compute():
        try:
            result = await run_in_threadpool(
                ff1.get_session_meta, year, event, session_code
            )
        except Exception as exc:
            raise HTTPException(
                502, f"Failed to load session {year} {event} {session_code}: {exc}"
            ) from exc
        return result.model_dump()

    return await cache.get_or_compute(key, compute)


@router.get(
    "/session/{year}/{event}/{session_code}/results",
    response_model=SessionResultsResponse,
)
async def session_results(year: int, event: str, session_code: str) -> SessionResultsResponse:
    """Official session classification with each driver's fastest lap."""
    cache = get_response_cache()
    key = make_key("session_results", year=year, event=event, session=session_code)

    async def compute():
        try:
            result = await run_in_threadpool(
                ff1.get_session_results, year, event, session_code
            )
        except Exception as exc:
            raise HTTPException(
                502, f"Failed to load results for {year} {event} {session_code}: {exc}"
            ) from exc
        return result.model_dump()

    return await cache.get_or_compute(key, compute)


@router.get(
    "/session/{year}/{event}/{session_code}/sectors",
    response_model=SessionSectorResponse,
)
async def session_sectors(year: int, event: str, session_code: str) -> SessionSectorResponse:
    """Best sector times per driver with session purple sectors and theoretical best."""
    cache = get_response_cache()
    key = make_key("session_sectors", year=year, event=event, session=session_code)

    async def compute():
        try:
            result = await run_in_threadpool(
                ff1.get_sector_leaderboard, year, event, session_code
            )
        except Exception as exc:
            raise HTTPException(
                502, f"Failed to load sector times for {year} {event} {session_code}: {exc}"
            ) from exc
        return result.model_dump()

    return await cache.get_or_compute(key, compute)
