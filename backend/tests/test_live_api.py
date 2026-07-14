"""Live router tests with a stubbed OpenF1 client (no network)."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

from app.models.live import LiveDriverState, LiveSession, LiveSnapshot


def _session(key: int = 9158) -> LiveSession:
    return LiveSession(
        session_key=key,
        meeting_key=1219,
        session_name="Race",
        session_type="Race",
        date_start="2024-03-02T15:00:00+00:00",
        date_end=None,
        location="Sakhir",
        country_name="Bahrain",
        year=2024,
    )


def _snapshot(key: int = 9158) -> LiveSnapshot:
    return LiveSnapshot(
        session_key=key,
        session_name="Race",
        timestamp="2024-03-02T15:10:00+00:00",
        drivers=[
            LiveDriverState(
                driver_number=1,
                abbreviation="VER",
                full_name="Max Verstappen",
                team_name="Red Bull Racing",
                team_color="#3671C6",
                position=1,
                gap_to_leader=0,
                interval=0,
                compound="SOFT",
                tyre_age=3,
                speed=298,
                drs=1,
                x=100.0,
                y=200.0,
            )
        ],
        weather=None,
    )


def test_live_latest(client):
    stub = AsyncMock()
    stub.latest_session = AsyncMock(return_value=_session())
    with patch("app.routers.live.get_openf1_client", return_value=stub):
        res = client.get("/api/live/latest")
    assert res.status_code == 200
    assert res.json()["session_key"] == 9158
    assert res.json()["session_name"] == "Race"


def test_live_sessions(client):
    stub = AsyncMock()
    stub.sessions = AsyncMock(return_value=[_session(1), _session(2)])
    with patch("app.routers.live.get_openf1_client", return_value=stub):
        res = client.get("/api/live/sessions?year=2024")
    assert res.status_code == 200
    assert len(res.json()) == 2


def test_live_snapshot(client):
    stub = AsyncMock()
    stub.build_snapshot = AsyncMock(return_value=_snapshot())
    with patch("app.routers.live.get_openf1_client", return_value=stub):
        res = client.get("/api/live/snapshot/9158")
    assert res.status_code == 200
    body = res.json()
    assert body["session_key"] == 9158
    assert body["drivers"][0]["abbreviation"] == "VER"


def test_live_ws_streams_snapshot(client):
    stub = AsyncMock()
    stub.drivers = AsyncMock(return_value={1: {"name_acronym": "VER"}})
    stub.build_snapshot = AsyncMock(return_value=_snapshot())
    with patch("app.routers.live.get_openf1_client", return_value=stub):
        with client.websocket_connect("/api/live/ws/9158") as ws:
            raw = ws.receive_text()
    assert "VER" in raw
    assert "9158" in raw
