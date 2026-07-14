from __future__ import annotations

from app.models.live import LiveDriverState, LiveWeather
from app.strategy.live_intelligence import build_live_intelligence, run_live_what_if


def _driver(
    number: int,
    abbreviation: str,
    position: int,
    gap: float,
    interval: float,
    *,
    tyre_age: int,
    compound: str = "MEDIUM",
    drs: int = 0,
) -> LiveDriverState:
    return LiveDriverState(
        driver_number=number,
        abbreviation=abbreviation,
        position=position,
        gap_to_leader=gap,
        interval=interval,
        tyre_age=tyre_age,
        compound=compound,
        drs=drs,
    )


def test_decision_engine_finds_attack_and_tyre_cliff():
    drivers = [
        _driver(1, "VER", 1, 0.0, 0.0, tyre_age=14),
        _driver(4, "NOR", 2, 0.72, 0.72, tyre_age=8, drs=12),
        _driver(16, "LEC", 3, 2.8, 2.08, tyre_age=28),
    ]
    intelligence = build_live_intelligence(
        drivers,
        weather=LiveWeather(track_temperature=46, rainfall=0),
        timestamp="2026-07-01T12:00:00Z",
    )
    kinds = {insight.kind for insight in intelligence.insights}
    assert "attack" in kinds
    assert "tyre-cliff" in kinds
    attack = next(insight for insight in intelligence.insights if insight.kind == "attack")
    assert "NOR" in attack.title
    assert attack.confidence >= 80
    assert intelligence.battles_detected == 2


def test_rejoin_what_if_is_explainable():
    drivers = [
        _driver(1, "VER", 1, 0.0, 0.0, tyre_age=15),
        _driver(4, "NOR", 2, 8.0, 8.0, tyre_age=20),
        _driver(16, "LEC", 3, 18.0, 10.0, tyre_age=17),
        _driver(81, "PIA", 4, 30.0, 12.0, tyre_age=12),
    ]
    result = run_live_what_if(
        drivers,
        4,
        pit_in_laps=2,
        compound="HARD",
        pit_loss=22.0,
    )
    assert result.projected_rejoin_position == 4
    assert result.compound == "HARD"
    assert result.confidence > 0
    assert len(result.assumptions) == 3
    assert "Pit in 2 laps" in result.verdict


def test_position_only_feed_does_not_invent_a_free_stop():
    drivers = [
        LiveDriverState(
            driver_number=number,
            abbreviation=f"D{number}",
            position=number,
            gap_to_leader=None,
            interval=None,
        )
        for number in range(1, 21)
    ]

    intelligence = build_live_intelligence(drivers)

    assert intelligence.data_quality == "limited"
    assert not any(insight.kind == "pit-window" for insight in intelligence.insights)
    assert all(
        projection.projected_position is None
        for projection in intelligence.rejoin_projections
    )
