"""Tyre/strategy analysis (Feature 2) + Monte Carlo simulator (Feature 3)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool

from ..cache.response_cache import get_response_cache, make_key
from ..data import strategy_service as svc
from ..models.strategy import (
    HistogramBin,
    SimulationResponse,
    StintAnalysisResponse,
    StintPlan,
    StrategyRequest,
    StrategyResult,
    UndercutResponse,
)
from ..strategy import simulator as sim
from ..strategy.validation import validate_strategy_lap_totals
from ..rate_limit import enforce_rate_limit

router = APIRouter(prefix="/api/strategy", tags=["strategy"])

# Default per-lap noise (s) when the request doesn't override it. Chosen to be a
# plausible lap-to-lap variability for a clean stint.
_DEFAULT_LAP_NOISE = 0.25


@router.get("/stints/{year}/{event}/{session_code}", response_model=StintAnalysisResponse)
async def stint_analysis(
    year: int, event: str, session_code: str = "R"
) -> StintAnalysisResponse:
    cache = get_response_cache()
    key = make_key("stints", year=year, event=event, session=session_code)

    async def compute():
        try:
            return await run_in_threadpool(
                svc.get_stint_analysis, year, event, session_code
            )
        except Exception as exc:
            raise HTTPException(502, f"Failed to analyse stints: {exc}") from exc

    return await cache.get_or_compute(key, compute)


@router.get("/undercut/{year}/{event}/{session_code}", response_model=UndercutResponse)
async def undercut(year: int, event: str, session_code: str = "R") -> UndercutResponse:
    cache = get_response_cache()
    key = make_key("undercut", year=year, event=event, session=session_code)

    async def compute():
        try:
            return await run_in_threadpool(
                svc.get_undercut_analysis, year, event, session_code
            )
        except Exception as exc:
            raise HTTPException(502, f"Failed to analyse undercuts: {exc}") from exc

    return await cache.get_or_compute(key, compute)


@router.get("/model/{year}/{event}/{session_code}")
async def strategy_model(year: int, event: str, session_code: str = "R") -> dict:
    """Return the fitted degradation/fuel model + auto pit-loss for a race so the
    simulator UI can show assumptions and seed default strategies."""
    cache = get_response_cache()
    key = make_key("model", year=year, event=event, session=session_code)

    async def compute():
        try:
            fit, total_laps, event_name, pit_loss = await run_in_threadpool(
                svc.build_degradation_fit, year, event, session_code
            )
        except Exception as exc:
            raise HTTPException(502, f"Failed to fit strategy model: {exc}") from exc
        if not fit.compounds or total_laps <= 0:
            raise HTTPException(
                422,
                "Not enough clean race data to fit a strategy model for this session.",
            )
        return svc.strategy_model_payload(
            fit,
            year,
            event_name,
            session_code,
            total_laps,
            pit_loss if pit_loss is not None else 22.0,
            _DEFAULT_LAP_NOISE,
        )

    return await cache.get_or_compute(key, compute)


@router.post("/simulate", response_model=SimulationResponse)
async def simulate(req: StrategyRequest, request: Request) -> SimulationResponse:
    """Run the Monte Carlo simulator across the submitted strategies.

    The fitted model is cached, but the simulation itself is fast and runs fresh
    so what-if controls feel instant.
    """
    enforce_rate_limit(
        request, bucket="strategy-simulate", limit=24, window_seconds=60
    )
    try:
        fit, total_laps, event_name, auto_pit_loss = await run_in_threadpool(
            svc.build_degradation_fit, req.year, req.event, req.session_code
        )
    except Exception as exc:
        raise HTTPException(502, f"Failed to fit strategy model: {exc}") from exc

    if not fit.compounds:
        raise HTTPException(422, "No fitted compounds available for this race.")

    pit_loss = (
        req.pit_loss_override
        if req.pit_loss_override is not None
        else (auto_pit_loss if auto_pit_loss is not None else 22.0)
    )
    lap_noise = req.lap_noise_override if req.lap_noise_override is not None else _DEFAULT_LAP_NOISE

    # Build simulator strategies; validate stint lap totals against race length.
    strategies: list[sim.Strategy] = []
    for plan in req.strategies:
        stints = [sim.Stint(compound=s.compound.upper(), laps=s.laps) for s in plan.stints]
        strategies.append(sim.Strategy(name=plan.name, stints=stints))

    for err in validate_strategy_lap_totals(
        [(s.name, s.total_laps) for s in strategies], total_laps
    ):
        raise HTTPException(422, err.message)

    outcomes = await run_in_threadpool(
        sim.run_simulation,
        fit,
        strategies,
        pit_loss,
        iterations=req.iterations,
        lap_noise=lap_noise,
        seed=req.seed,
    )

    best_mean = min(o.mean for o in outcomes)
    results: list[StrategyResult] = []
    for o in outcomes:
        bins = sim.histogram(o.samples, bins=30)
        results.append(
            StrategyResult(
                name=o.name,
                stops=o.stops,
                stint_summary=[StintPlan(compound=s.compound, laps=s.laps) for s in o.stints],
                mean_time=round(o.mean, 3),
                median_time=round(o.median, 3),
                std_time=round(o.std, 3),
                p10=round(o.percentile(10), 3),
                p90=round(o.percentile(90), 3),
                best_time=round(float(o.samples.min()), 3),
                worst_time=round(float(o.samples.max()), 3),
                histogram=[
                    HistogramBin(edge_low=round(lo, 2), edge_high=round(hi, 2), count=c)
                    for lo, hi, c in bins
                ],
                delta_to_best=round(o.mean - best_mean, 3),
            )
        )
    results.sort(key=lambda r: r.mean_time)

    model_payload = svc.strategy_model_payload(
        fit, req.year, event_name, req.session_code, total_laps, pit_loss, lap_noise
    )
    return SimulationResponse(
        model=model_payload,
        iterations=req.iterations,
        seed=req.seed,
        results=results,
        best_strategy=results[0].name if results else "",
    )
