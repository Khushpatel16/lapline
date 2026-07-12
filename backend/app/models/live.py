"""Pydantic models for OpenF1-backed live mode."""
from __future__ import annotations

from pydantic import BaseModel, Field


class LiveMeeting(BaseModel):
    meeting_key: int
    meeting_name: str
    location: str | None = None
    country_name: str | None = None
    year: int | None = None


class LiveSession(BaseModel):
    session_key: int
    meeting_key: int
    session_name: str
    session_type: str | None = None
    date_start: str | None = None
    date_end: str | None = None
    location: str | None = None
    country_name: str | None = None
    year: int | None = None


class LiveDriverState(BaseModel):
    driver_number: int
    abbreviation: str | None = None
    full_name: str | None = None
    team_name: str | None = None
    team_color: str | None = None
    position: int | None = None
    gap_to_leader: float | str | None = Field(
        None, description="Seconds to leader, or 'LAP' string when lapped"
    )
    interval: float | str | None = Field(None, description="Gap to car ahead (s)")
    last_lap_time: float | None = None
    current_lap: int | None = None
    compound: str | None = None
    tyre_age: int | None = Field(None, description="Laps on current set")
    pit_stops: int = 0
    position_change: int | None = Field(
        None, description="Places gained (+) or lost (-) over the sampled window"
    )
    is_pit_out_lap: bool = False
    speed: int | None = None
    drs: int | None = None
    x: float | None = None
    y: float | None = None


class LiveWeather(BaseModel):
    air_temperature: float | None = None
    track_temperature: float | None = None
    humidity: float | None = None
    rainfall: int | None = None
    wind_speed: float | None = None


class RaceControlState(BaseModel):
    category: str | None = None
    flag: str | None = None
    message: str
    lap_number: int | None = None
    timestamp: str | None = None


class LiveInsight(BaseModel):
    id: str
    kind: str
    severity: str = Field(pattern=r"^(critical|high|medium|info)$")
    title: str
    summary: str
    confidence: int = Field(ge=0, le=100)
    driver_numbers: list[int] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    action: str | None = None


class RejoinProjection(BaseModel):
    driver_number: int
    current_position: int | None = None
    projected_position: int | None = None
    pit_loss_seconds: float
    rejoins_between: list[int] = Field(default_factory=list)
    traffic_risk: str = Field(pattern=r"^(low|medium|high)$")


class LiveIntelligence(BaseModel):
    headline: str
    generated_at: str
    insights: list[LiveInsight] = Field(default_factory=list)
    rejoin_projections: list[RejoinProjection] = Field(default_factory=list)
    battles_detected: int = 0
    data_quality: str = Field(pattern=r"^(high|medium|limited)$")
    model_version: str = "decision-window-v1"
    disclaimer: str = (
        "Probabilistic fan analysis from public timing data; not team telemetry."
    )


class LiveSnapshot(BaseModel):
    """A normalized snapshot streamed to every connected second screen."""

    session_key: int
    session_name: str | None = None
    timestamp: str = Field(..., description="ISO timestamp of this snapshot")
    source_timestamp: str | None = None
    lap_number: int | None = None
    phase: str = "unknown"
    drivers: list[LiveDriverState]
    weather: LiveWeather | None = None
    race_control: RaceControlState | None = None
    intelligence: LiveIntelligence | None = None


class GapHistoryPoint(BaseModel):
    timestamp: str
    driver_number: int
    gap_to_leader: float | None = None


class LiveWhatIfRequest(BaseModel):
    session_key: int
    driver_number: int
    pit_in_laps: int = Field(0, ge=0, le=8)
    compound: str | None = Field(None, max_length=16)
    assumed_pit_loss: float | None = Field(None, ge=5, le=60)


class LiveWhatIfResponse(BaseModel):
    driver_number: int
    current_position: int | None
    projected_rejoin_position: int | None
    pit_in_laps: int
    compound: str | None = None
    estimated_time_loss: float
    traffic_risk: str
    rejoins_between: list[int] = Field(default_factory=list)
    verdict: str
    confidence: int = Field(ge=0, le=100)
    assumptions: list[str] = Field(default_factory=list)


LiveSnapshot.model_rebuild()
