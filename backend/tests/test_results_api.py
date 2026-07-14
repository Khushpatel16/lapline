"""Session results endpoint with mocked FastF1 data."""
from __future__ import annotations

from unittest.mock import patch

from app.models.common import SessionResultRow, SessionResultsResponse


def _sample_results() -> SessionResultsResponse:
    return SessionResultsResponse(
        year=2024,
        event_name="Bahrain Grand Prix",
        session_name="Qualifying",
        session_code="Q",
        results=[
            SessionResultRow(
                position=1,
                driver="VER",
                full_name="Max Verstappen",
                team_name="Red Bull Racing",
                team_color="#3671C6",
                grid_position=1,
                time_or_gap="0:01:29.179",
                status="Finished",
                points=None,
                best_lap_time=89.179,
            ),
            SessionResultRow(
                position=2,
                driver="LEC",
                full_name="Charles Leclerc",
                team_name="Ferrari",
                team_color="#E8002D",
                grid_position=2,
                time_or_gap="+0.228",
                status="Finished",
                points=None,
                best_lap_time=89.407,
            ),
        ],
    )


def test_session_results(client):
    with patch("app.routers.meta.ff1.get_session_results", return_value=_sample_results()):
        res = client.get("/api/session/2024/Bahrain%20Grand%20Prix/Q/results")
    assert res.status_code == 200
    body = res.json()
    assert body["session_code"] == "Q"
    assert len(body["results"]) == 2
    assert body["results"][0]["driver"] == "VER"
    assert body["results"][0]["best_lap_time"] == 89.179


def test_session_results_upstream_error(client):
    with patch(
        "app.routers.meta.ff1.get_session_results",
        side_effect=RuntimeError("FastF1 unavailable"),
    ):
        res = client.get("/api/session/2024/Bahrain/Q/results")
    assert res.status_code == 502
    assert "Failed to load results" in res.json()["detail"]
