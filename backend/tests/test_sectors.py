"""Sector leaderboard pure logic and API tests."""
from __future__ import annotations

from unittest.mock import patch

from app.models.common import SectorLeaderboardRow, SessionSectorResponse
from app.telemetry.sectors import build_sector_leaderboard


def test_build_sector_leaderboard_purple_and_gaps():
    result = build_sector_leaderboard(
        year=2024,
        event_name="Monaco Grand Prix",
        session_name="Qualifying",
        session_code="Q",
        entries=[
            {
                "driver": "VER",
                "full_name": "Max Verstappen",
                "team_name": "Red Bull",
                "team_color": "#3671C6",
                "best_s1": 22.0,
                "best_s2": 30.0,
                "best_s3": 25.0,
            },
            {
                "driver": "LEC",
                "full_name": "Charles Leclerc",
                "team_name": "Ferrari",
                "team_color": "#E8002D",
                "best_s1": 22.1,
                "best_s2": 29.8,
                "best_s3": 25.2,
            },
            {
                "driver": "HAM",
                "full_name": "Lewis Hamilton",
                "team_name": "Mercedes",
                "team_color": "#27F4D2",
                "best_s1": 22.0,
                "best_s2": 30.1,
                "best_s3": 25.0,
            },
        ],
    )

    assert result.purple_s1 == 22.0
    assert result.purple_s2 == 29.8
    assert result.purple_s3 == 25.0
    assert result.session_theoretical_best == 22.0 + 29.8 + 25.0

    lec = next(r for r in result.rows if r.driver == "LEC")
    assert lec.theoretical_best == 22.1 + 29.8 + 25.2
    assert lec.gap_to_session_best == lec.theoretical_best - result.session_theoretical_best
    assert lec.purple_s2 is True
    assert lec.purple_s1 is False

    # VER has the best theoretical among the three
    assert result.rows[0].driver == "VER"


def test_build_sector_leaderboard_empty():
    result = build_sector_leaderboard(
        year=2024,
        event_name="Test",
        session_name="FP1",
        session_code="FP1",
        entries=[],
    )
    assert result.rows == []
    assert result.session_theoretical_best is None


def _sample_sectors() -> SessionSectorResponse:
    return SessionSectorResponse(
        year=2024,
        event_name="Bahrain Grand Prix",
        session_name="Qualifying",
        session_code="Q",
        purple_s1=28.1,
        purple_s2=31.2,
        purple_s3=26.4,
        session_theoretical_best=85.7,
        rows=[
            SectorLeaderboardRow(
                driver="VER",
                full_name="Max Verstappen",
                team_name="Red Bull Racing",
                team_color="#3671C6",
                best_s1=28.1,
                best_s2=31.2,
                best_s3=26.4,
                theoretical_best=85.7,
                gap_to_session_best=0.0,
                purple_s1=True,
                purple_s2=True,
                purple_s3=True,
            ),
        ],
    )


def test_session_sectors_api(client):
    with patch("app.routers.meta.ff1.get_sector_leaderboard", return_value=_sample_sectors()):
        res = client.get("/api/session/2024/Bahrain%20Grand%20Prix/Q/sectors")
    assert res.status_code == 200
    body = res.json()
    assert body["session_code"] == "Q"
    assert body["purple_s1"] == 28.1
    assert len(body["rows"]) == 1
    assert body["rows"][0]["driver"] == "VER"


def test_session_sectors_upstream_error(client):
    with patch(
        "app.routers.meta.ff1.get_sector_leaderboard",
        side_effect=RuntimeError("FastF1 unavailable"),
    ):
        res = client.get("/api/session/2024/Bahrain/Q/sectors")
    assert res.status_code == 502
    assert "Failed to load sector times" in res.json()["detail"]
