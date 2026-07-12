"""Pydantic models for lap, telemetry, comparison and track-dominance endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field


class LapSummary(BaseModel):
    """A single lap row, trimmed to what the UI needs."""

    lap_number: int
    driver: str
    lap_time: float | None = Field(None, description="Lap time in seconds")
    sector1: float | None = None
    sector2: float | None = None
    sector3: float | None = None
    compound: str | None = None
    tyre_life: int | None = Field(None, description="Laps on this set of tyres")
    stint: int | None = None
    is_personal_best: bool = False
    is_accurate: bool = Field(
        False, description="FastF1's IsAccurate flag — safe for performance analysis"
    )
    pit_in: bool = False
    pit_out: bool = False
    position: int | None = None
    speed_trap: float | None = Field(None, description="Top speed (km/h) where available")


class DriverLaps(BaseModel):
    driver: DriverRef
    fastest_lap_number: int | None = None
    laps: list[LapSummary]


class DriverRef(BaseModel):
    abbreviation: str
    driver_number: str | None = None
    full_name: str | None = None
    team_name: str | None = None
    team_color: str | None = None


# DriverLaps references DriverRef defined after it; rebuild to resolve.
DriverLaps.model_rebuild()


class TelemetryChannels(BaseModel):
    """Distance-aligned telemetry channels for one lap.

    All arrays share the same length and index, aligned on `distance`.
    """

    driver: str
    lap_number: int
    lap_time: float | None = None
    compound: str | None = None
    distance: list[float] = Field(..., description="Metres travelled along the lap")
    speed: list[float] = Field(..., description="km/h")
    throttle: list[float] = Field(..., description="0-100 %")
    brake: list[float] = Field(..., description="0/1 (or 0-100) brake application")
    gear: list[int] = Field(..., description="Selected gear (n)")
    rpm: list[float]
    drs: list[int] = Field(..., description="DRS status code from FastF1")
    drs_active: list[bool] = Field(..., description="Decoded: DRS open/active")
    time: list[float] = Field(..., description="Seconds since lap start")
    x: list[float] = Field(default_factory=list, description="Track X position (FastF1 units)")
    y: list[float] = Field(default_factory=list, description="Track Y position (FastF1 units)")


class DeltaPoint(BaseModel):
    distance: float
    delta: float = Field(..., description="Cumulative time delta (compare - reference), seconds")


class TrackSegment(BaseModel):
    """A minisector of the track for the dominance map."""

    index: int
    points: list[list[float]] = Field(..., description="[[x, y], ...] polyline for this segment")
    winner: str = Field(..., description="Abbreviation of the faster driver in this minisector")
    time_a: float = Field(..., description="Reference driver time through the minisector (s)")
    time_b: float = Field(..., description="Compare driver time through the minisector (s)")
    delta: float = Field(..., description="time_b - time_a (negative => compare faster)")


class CompareResponse(BaseModel):
    """The flagship head-to-head payload."""

    year: int
    session_code: str
    event_name: str
    reference: TelemetryChannels
    compare: TelemetryChannels
    reference_driver: DriverRef
    compare_driver: DriverRef
    delta: list[DeltaPoint] = Field(..., description="Cumulative delta along the lap")
    track_segments: list[TrackSegment] = Field(..., description="Track-dominance minisectors")
    minisector_count: int
    summary: CompareSummary


class CompareSummary(BaseModel):
    reference_lap_time: float | None = None
    compare_lap_time: float | None = None
    gap: float | None = Field(None, description="compare - reference lap time (s)")
    reference_top_speed: float | None = None
    compare_top_speed: float | None = None
    reference_minisectors_won: int = 0
    compare_minisectors_won: int = 0


CompareResponse.model_rebuild()
