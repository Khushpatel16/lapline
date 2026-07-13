"""Lap, telemetry and head-to-head comparison endpoints (Feature 1)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.concurrency import run_in_threadpool

from ..cache.response_cache import get_response_cache, make_key
from ..data import fastf1_service as ff1
from ..models.telemetry import CompareResponse, DriverLaps, TelemetryChannels

router = APIRouter(prefix="/api", tags=["telemetry"])


@router.get("/laps/{year}/{event}/{session_code}/{driver}", response_model=DriverLaps)
async def driver_laps(year: int, event: str, session_code: str, driver: str) -> DriverLaps:
    cache = get_response_cache()
    key = make_key("laps", year=year, event=event, session=session_code, driver=driver)

    async def compute():
        try:
            return await run_in_threadpool(
                ff1.get_driver_laps, year, event, session_code, driver
            )
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(502, f"Failed to load laps: {exc}") from exc

    return await cache.get_or_compute(key, compute)


@router.get(
    "/telemetry/{year}/{event}/{session_code}/{driver}", response_model=TelemetryChannels
)
async def lap_telemetry(
    year: int,
    event: str,
    session_code: str,
    driver: str,
    lap: int | None = Query(None, description="Lap number; omit for the driver's fastest lap"),
) -> TelemetryChannels:
    cache = get_response_cache()
    key = make_key(
        "telemetry", year=year, event=event, session=session_code, driver=driver, lap=lap
    )

    async def compute():
        try:
            result = await run_in_threadpool(
                ff1.get_lap_telemetry, year, event, session_code, driver, lap
            )
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(502, f"Failed to load telemetry: {exc}") from exc
        return result.model_dump()

    return await cache.get_or_compute(key, compute)


@router.get("/compare/{year}/{event}/{session_code}", response_model=CompareResponse)
async def compare(
    year: int,
    event: str,
    session_code: str,
    driver_a: str = Query(..., description="Reference driver abbreviation, e.g. VER"),
    driver_b: str = Query(..., description="Comparison driver abbreviation, e.g. HAM"),
    lap_a: int | None = Query(None, description="Reference lap number (default: fastest)"),
    lap_b: int | None = Query(None, description="Comparison lap number (default: fastest)"),
    minisectors: int = Query(25, ge=5, le=60),
) -> CompareResponse:
    """The flagship head-to-head: distance-aligned channels, cumulative delta,
    and the track-dominance minisector map."""
    cache = get_response_cache()
    key = make_key(
        "compare",
        year=year,
        event=event,
        session=session_code,
        a=driver_a,
        b=driver_b,
        la=lap_a,
        lb=lap_b,
        ms=minisectors,
    )

    async def compute():
        try:
            return await run_in_threadpool(
                ff1.compute_comparison,
                year,
                event,
                session_code,
                driver_a,
                driver_b,
                lap_a,
                lap_b,
                minisectors,
            )
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(502, f"Failed to compute comparison: {exc}") from exc

    return await cache.get_or_compute(key, compute)
