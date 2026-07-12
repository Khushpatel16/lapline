"""Pydantic models for tyre/stint analysis and the Monte Carlo simulator."""
from __future__ import annotations

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- #
# Tyre & stint analysis                                                        #
# --------------------------------------------------------------------------- #
class StintInfo(BaseModel):
    driver: str
    stint_number: int
    compound: str
    start_lap: int
    end_lap: int
    lap_count: int
    avg_lap_time: float | None = None


class DegradationPoint(BaseModel):
    tyre_life: int
    lap_time: float
    driver: str
    lap_number: int


class CompoundDegradation(BaseModel):
    compound: str
    points: list[DegradationPoint]
    # Fitted linear trend: lap_time = intercept + slope * tyre_life
    slope: float | None = Field(None, description="Seconds lost per lap of tyre age")
    intercept: float | None = None
    sample_size: int = 0


class PitStop(BaseModel):
    driver: str
    lap: int = Field(..., description="Lap on which the car pitted (in-lap)")
    stationary_estimate: float | None = Field(
        None, description="Estimated stationary/pit time (s) where derivable"
    )
    compound_before: str | None = None
    compound_after: str | None = None


class StintAnalysisResponse(BaseModel):
    year: int
    session_code: str
    event_name: str
    total_laps: int | None = None
    stints: list[StintInfo]
    degradation: list[CompoundDegradation]
    pit_stops: list[PitStop]
    pit_loss_estimate: float | None = Field(
        None, description="Estimated pit-lane time loss for the circuit (s)"
    )


class UndercutPair(BaseModel):
    driver_a: str
    driver_b: str
    a_pit_lap: int | None = None
    b_pit_lap: int | None = None
    # Net gain (seconds) of A over B attributable to the differing pit timing.
    net_gain_a: float | None = None
    verdict: str = Field(..., description="Human summary, e.g. 'VER undercut HAM by 1.8s'")


class UndercutResponse(BaseModel):
    year: int
    session_code: str
    event_name: str
    pairs: list[UndercutPair]


# --------------------------------------------------------------------------- #
# Monte Carlo strategy simulator                                               #
# --------------------------------------------------------------------------- #
class CompoundModel(BaseModel):
    """Fitted tyre model for one compound."""

    compound: str
    base_pace: float = Field(
        ..., description="Fresh-tyre lap time at the race-start fuel reference, lap 0 (s)"
    )
    deg_rate: float = Field(..., description="Seconds lost per lap of tyre age")
    sample_size: int
    r_squared: float | None = None


class StrategyModel(BaseModel):
    """The complete fitted model for a race, returned to the client so the
    simulator UI can display assumptions and run what-ifs transparently."""

    year: int
    session_code: str
    event_name: str
    total_laps: int
    compounds: list[CompoundModel]
    fuel_effect_per_lap: float = Field(
        ..., description="Seconds the car gains per lap as fuel burns off"
    )
    pit_loss: float = Field(..., description="Pit-lane time loss used by the sim (s)")
    base_lap_noise: float = Field(..., description="Per-lap gaussian noise std-dev (s)")
    reference_lap_time: float | None = Field(
        None, description="Fastest clean lap in the race for sanity-checking the model"
    )


class StintPlan(BaseModel):
    compound: str = Field(min_length=2, max_length=16, pattern=r"^[A-Za-z]+$")
    laps: int = Field(..., gt=0, le=200)


class StrategyRequest(BaseModel):
    year: int = Field(ge=2018, le=2100)
    session_code: str = Field("R", min_length=1, max_length=8)
    event: str = Field(min_length=1, max_length=120)
    strategies: list[StrategyPlan] = Field(..., min_length=1, max_length=12)
    iterations: int = Field(2000, ge=100, le=20000)
    seed: int | None = 42
    # Optional overrides; when omitted the fitted/auto values are used.
    pit_loss_override: float | None = Field(None, ge=0, le=60)
    lap_noise_override: float | None = Field(None, ge=0, le=10)


class StrategyPlan(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    stints: list[StintPlan] = Field(..., min_length=1, max_length=8)


StrategyRequest.model_rebuild()


class StrategyResult(BaseModel):
    name: str
    stops: int
    stint_summary: list[StintPlan]
    mean_time: float = Field(..., description="Expected total race time (s)")
    median_time: float
    std_time: float
    p10: float = Field(..., description="10th percentile finishing time (s)")
    p90: float = Field(..., description="90th percentile finishing time (s)")
    best_time: float
    worst_time: float
    histogram: list[HistogramBin]
    delta_to_best: float = Field(..., description="mean_time - best strategy mean_time (s)")


class HistogramBin(BaseModel):
    edge_low: float
    edge_high: float
    count: int


class SimulationResponse(BaseModel):
    model: StrategyModel
    iterations: int
    seed: int | None
    results: list[StrategyResult]
    best_strategy: str


StrategyResult.model_rebuild()
SimulationResponse.model_rebuild()
