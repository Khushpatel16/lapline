"""Shared Pydantic models for the meta/navigation endpoints."""
from __future__ import annotations

from pydantic import BaseModel, Field


class EventSummary(BaseModel):
    """One round of a season's calendar."""

    round_number: int = Field(..., description="Championship round number")
    country: str
    location: str
    official_event_name: str
    event_name: str
    event_date: str | None = Field(None, description="ISO date of the event (race day)")
    event_format: str | None = Field(None, description="conventional | sprint | sprint_shootout | ...")
    f1_api_support: bool = Field(
        True, description="Whether FastF1 has full timing/telemetry for this event"
    )


class SessionSummary(BaseModel):
    """One session within an event (FP1/FP2/FP3/Q/SQ/S/R)."""

    name: str = Field(..., description="Human name, e.g. 'Qualifying'")
    code: str = Field(..., description="Short code accepted by the API, e.g. 'Q', 'R', 'FP1'")
    date: str | None = None


class DriverInfo(BaseModel):
    """A driver entry within a session."""

    driver_number: str
    abbreviation: str = Field(..., description="3-letter code, e.g. 'VER'")
    full_name: str
    first_name: str | None = None
    last_name: str | None = None
    team_name: str | None = None
    team_color: str | None = Field(None, description="Hex color (with leading #) for the team")
    country_code: str | None = None
    headshot_url: str | None = None


class SessionMeta(BaseModel):
    """Top-level info about a loaded session."""

    year: int
    event_name: str
    session_name: str
    session_code: str
    circuit_name: str | None = None
    country: str | None = None
    date: str | None = None
    total_laps: int | None = None
    drivers: list[DriverInfo]


class SessionResultRow(BaseModel):
    """One row of the official session classification."""

    position: int
    driver: str = Field(..., description="3-letter code")
    full_name: str | None = None
    team_name: str | None = None
    team_color: str | None = None
    grid_position: int | None = None
    time_or_gap: str | None = Field(
        None, description="Race time, qualifying time, or gap string from results"
    )
    status: str | None = Field(None, description="Finished, +1 Lap, DNF, …")
    points: float | None = None
    best_lap_time: float | None = Field(None, description="Fastest lap in session (s)")


class SessionResultsResponse(BaseModel):
    year: int
    event_name: str
    session_name: str
    session_code: str
    results: list[SessionResultRow]


class SectorLeaderboardRow(BaseModel):
    """Per-driver best sector times and theoretical best lap."""

    driver: str
    full_name: str | None = None
    team_name: str | None = None
    team_color: str | None = None
    best_s1: float | None = Field(None, description="Personal best sector 1 (s)")
    best_s2: float | None = Field(None, description="Personal best sector 2 (s)")
    best_s3: float | None = Field(None, description="Personal best sector 3 (s)")
    theoretical_best: float | None = Field(
        None, description="Sum of personal best sectors (s)"
    )
    gap_to_session_best: float | None = Field(
        None, description="Gap to session theoretical best (s)"
    )
    purple_s1: bool = False
    purple_s2: bool = False
    purple_s3: bool = False


class SessionSectorResponse(BaseModel):
    year: int
    event_name: str
    session_name: str
    session_code: str
    purple_s1: float | None = None
    purple_s2: float | None = None
    purple_s3: float | None = None
    session_theoretical_best: float | None = Field(
        None, description="Session best theoretical lap (s) — sectors may mix drivers"
    )
    rows: list[SectorLeaderboardRow]


class ErrorResponse(BaseModel):
    detail: str
    code: str = "error"
