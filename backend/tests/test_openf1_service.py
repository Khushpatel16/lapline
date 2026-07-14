"""OpenF1 snapshot state tests that never touch the network."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from app.data.openf1_service import GAP_HISTORY_POINTS_PER_DRIVER, OpenF1Client
from app.models.live import LiveSession


@pytest.mark.asyncio
async def test_upcoming_session_loads_roster_without_polling_timing_streams():
    client = OpenF1Client()
    client.session_by_key = AsyncMock(
        return_value=LiveSession(
            session_key=99999,
            meeting_key=999,
            session_name="Practice 1",
            date_start="2100-07-24T11:00:00+00:00",
            date_end="2100-07-24T12:00:00+00:00",
            year=2100,
        )
    )
    client.drivers = AsyncMock(
        return_value={
            4: {
                "driver_number": 4,
                "name_acronym": "NOR",
                "full_name": "Lando Norris",
                "team_name": "McLaren",
                "team_colour": "F47600",
            }
        }
    )
    client._get = AsyncMock(return_value=[])

    try:
        snapshot = await client.build_snapshot(99999)
    finally:
        await client.aclose()

    assert snapshot.phase == "upcoming"
    assert snapshot.drivers[0].abbreviation == "NOR"
    assert snapshot.drivers[0].position is None
    client._get.assert_not_awaited()


@pytest.mark.asyncio
async def test_gap_history_is_evenly_bounded_per_driver():
    client = OpenF1Client()
    rows = [
        {
            "driver_number": 4,
            "date": f"2026-07-19T14:{index // 60:02d}:{index % 60:02d}+00:00",
            "gap_to_leader": str(index / 10),
        }
        for index in range(500)
    ]
    client._get = AsyncMock(return_value=rows)

    try:
        history = await client.gap_history(99999)
    finally:
        await client.aclose()

    assert len(history) == GAP_HISTORY_POINTS_PER_DRIVER
    assert history[0].gap_to_leader == 0
    assert history[-1].gap_to_leader == 49.9
