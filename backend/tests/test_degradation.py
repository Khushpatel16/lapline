"""Tests for the tyre-degradation + fuel-correction fit."""
from __future__ import annotations

import math

from app.strategy.degradation import fit_degradation_model, linear_trend


def _synthetic_laps():
    """Generate laps from a known ground-truth model (no noise).

    lap_time = base_c + deg_c * tyre_age + fuel_coeff * race_lap
    SOFT:   base 90.0, deg 0.10/lap
    MEDIUM: base 91.0, deg 0.05/lap
    fuel_coeff = -0.03 (later laps quicker as fuel burns off)

    We simulate TWO drivers running the compounds in *opposite* stint order.
    This is important: if a compound only ever appeared at race laps equal to
    its tyre age (single driver, fixed order), degradation and fuel would be
    collinear and unidentifiable. Real races break this because each compound is
    run across varied race laps — so we replicate that here.
    """
    laps = []
    truth = {"SOFT": (90.0, 0.10), "MEDIUM": (91.0, 0.05)}
    fuel = -0.03
    orders = {
        "VER": ("SOFT", "MEDIUM"),  # SOFT laps 1-20, MEDIUM laps 21-40
        "HAM": ("MEDIUM", "SOFT"),  # MEDIUM laps 1-20, SOFT laps 21-40
    }
    for driver, order in orders.items():
        race_lap = 0
        for compound in order:
            base, deg = truth[compound]
            for tyre_age in range(1, 21):
                race_lap += 1
                laps.append(
                    {
                        "driver": driver,
                        "compound": compound,
                        "tyre_life": tyre_age,
                        "lap_number": race_lap,
                        "lap_time": base + deg * tyre_age + fuel * race_lap,
                    }
                )
    return laps


def test_recovers_known_degradation_and_fuel():
    fit = fit_degradation_model(_synthetic_laps())
    assert set(fit.compounds) == {"SOFT", "MEDIUM"}

    soft = fit.compounds["SOFT"]
    medium = fit.compounds["MEDIUM"]

    assert math.isclose(soft.deg_rate, 0.10, abs_tol=1e-6)
    assert math.isclose(medium.deg_rate, 0.05, abs_tol=1e-6)
    assert math.isclose(soft.base_pace, 90.0, abs_tol=1e-4)
    assert math.isclose(medium.base_pace, 91.0, abs_tol=1e-4)
    # fuel_effect_per_lap is reported as a positive magnitude.
    assert math.isclose(fit.fuel_effect_per_lap, 0.03, abs_tol=1e-6)
    # Perfect data => near-perfect fit.
    assert fit.overall_r_squared is not None and fit.overall_r_squared > 0.999


def test_predict_matches_truth():
    fit = fit_degradation_model(_synthetic_laps())
    # SOFT at tyre_age 5, race lap 5: 90 + 0.10*5 - 0.03*5 = 90.35
    pred = fit.predict("SOFT", 5, 5)
    assert math.isclose(pred, 90.0 + 0.10 * 5 - 0.03 * 5, abs_tol=1e-4)


def test_unknown_compound_falls_back():
    fit = fit_degradation_model(_synthetic_laps())
    # Should not raise; falls back to the most-sampled compound.
    val = fit.predict("WET", 3, 10)
    assert val > 0


def test_empty_input_returns_empty_fit():
    fit = fit_degradation_model([])
    assert fit.compounds == {}
    assert fit.fuel_effect_per_lap == 0.0


def test_linear_trend_basic():
    slope, intercept = linear_trend([1, 2, 3, 4], [2, 4, 6, 8])
    assert math.isclose(slope, 2.0, abs_tol=1e-9)
    assert math.isclose(intercept, 0.0, abs_tol=1e-9)


def test_linear_trend_degenerate():
    assert linear_trend([1], [1]) == (None, None)
    assert linear_trend([2, 2, 2], [1, 2, 3]) == (None, None)
