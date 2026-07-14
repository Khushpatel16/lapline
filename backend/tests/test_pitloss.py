"""Tests for empirical pit-loss estimation."""
from __future__ import annotations

import math

from app.strategy.pitloss import estimate_pit_loss


def _green_lap(driver, lap, t):
    return {
        "driver": driver,
        "lap_number": lap,
        "lap_time": t,
        "pit_in": False,
        "pit_out": False,
    }


def test_single_stop_pit_loss():
    # Reference green pace ~90s. In-lap loses 18s, out-lap loses 4s => 22s total.
    laps = [_green_lap("VER", i, 90.0) for i in range(1, 6)]
    laps.append(
        {"driver": "VER", "lap_number": 6, "lap_time": 108.0, "pit_in": True, "pit_out": False}
    )
    laps.append(
        {"driver": "VER", "lap_number": 7, "lap_time": 94.0, "pit_in": False, "pit_out": True}
    )
    laps += [_green_lap("VER", i, 90.0) for i in range(8, 13)]
    est = estimate_pit_loss(laps)
    assert math.isclose(est, 22.0, abs_tol=1e-6)


def test_median_across_drivers():
    laps = []
    # Two drivers with different pit losses 20 and 24 => median 22.
    for driver, total in (("VER", 20.0), ("HAM", 24.0)):
        laps += [_green_lap(driver, i, 90.0) for i in range(1, 6)]
        laps.append(
            {
                "driver": driver,
                "lap_number": 6,
                "lap_time": 90.0 + total,
                "pit_in": True,
                "pit_out": False,
            }
        )
        laps.append(
            {
                "driver": driver,
                "lap_number": 7,
                "lap_time": 90.0,
                "pit_in": False,
                "pit_out": True,
            }
        )
        laps += [_green_lap(driver, i, 90.0) for i in range(8, 13)]
    est = estimate_pit_loss(laps)
    assert math.isclose(est, 22.0, abs_tol=1e-6)


def test_no_pit_events_returns_fallback():
    laps = [_green_lap("VER", i, 90.0) for i in range(1, 11)]
    assert estimate_pit_loss(laps, fallback=23.5) == 23.5


def test_empty_returns_none():
    assert estimate_pit_loss([]) is None


def test_outlier_pit_lap_ignored():
    # A safety-car-distorted "pit" of +120s must be filtered out (> 60s cap),
    # leaving the clean 22s stop.
    laps = [_green_lap("VER", i, 90.0) for i in range(1, 6)]
    laps.append(
        {"driver": "VER", "lap_number": 6, "lap_time": 108.0, "pit_in": True, "pit_out": False}
    )
    laps.append(
        {"driver": "VER", "lap_number": 7, "lap_time": 94.0, "pit_in": False, "pit_out": True}
    )
    laps += [_green_lap("VER", i, 90.0) for i in range(8, 14)]
    laps.append(
        {"driver": "VER", "lap_number": 15, "lap_time": 220.0, "pit_in": True, "pit_out": False}
    )
    laps.append(
        {"driver": "VER", "lap_number": 16, "lap_time": 90.0, "pit_in": False, "pit_out": True}
    )
    laps += [_green_lap("VER", i, 90.0) for i in range(17, 22)]
    est = estimate_pit_loss(laps)
    assert math.isclose(est, 22.0, abs_tol=1e-6)
