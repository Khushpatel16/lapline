"""Simulate endpoint validation with a stubbed degradation fit."""
from __future__ import annotations

from unittest.mock import patch

from app.strategy.degradation import CompoundFit, DegradationFit


def _fit() -> tuple[DegradationFit, int, str, float]:
    fit = DegradationFit(fuel_effect_per_lap=0.03, reference_lap_time=89.0)
    fit.compounds = {
        "MEDIUM": CompoundFit("MEDIUM", base_pace=91.0, deg_rate=0.05, sample_size=40),
        "HARD": CompoundFit("HARD", base_pace=92.0, deg_rate=0.02, sample_size=40),
    }
    return fit, 20, "Test Grand Prix", 22.0


def test_simulate_rejects_wrong_lap_total(client):
    payload = {
        "year": 2024,
        "event": "Test Grand Prix",
        "session_code": "R",
        "strategies": [
            {
                "name": "bad",
                "stints": [{"compound": "MEDIUM", "laps": 10}, {"compound": "HARD", "laps": 5}],
            }
        ],
        "iterations": 200,
        "seed": 1,
    }
    with patch("app.routers.strategy.svc.build_degradation_fit", return_value=_fit()):
        res = client.post("/api/strategy/simulate", json=payload)
    assert res.status_code == 422
    assert "20 laps" in res.json()["detail"]


def test_simulate_runs_with_valid_plan(client):
    payload = {
        "year": 2024,
        "event": "Test Grand Prix",
        "session_code": "R",
        "strategies": [
            {
                "name": "1-stop",
                "stints": [{"compound": "MEDIUM", "laps": 10}, {"compound": "HARD", "laps": 10}],
            }
        ],
        "iterations": 300,
        "seed": 7,
        "pit_loss_override": 22.0,
        "lap_noise_override": 0.0,
    }
    with patch("app.routers.strategy.svc.build_degradation_fit", return_value=_fit()):
        res = client.post("/api/strategy/simulate", json=payload)
    assert res.status_code == 200
    body = res.json()
    assert body["best_strategy"] == "1-stop"
    assert body["iterations"] == 300
    assert len(body["results"]) == 1
    assert body["results"][0]["delta_to_best"] == 0.0
