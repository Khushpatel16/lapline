"""Tests for the Monte Carlo simulator: determinism and correctness."""
from __future__ import annotations

import math

import numpy as np

from app.strategy.degradation import CompoundFit, DegradationFit
from app.strategy.simulator import (
    Stint,
    Strategy,
    run_simulation,
    simulate_strategy,
    undercut_window,
)


def _model() -> DegradationFit:
    fit = DegradationFit(fuel_effect_per_lap=0.03, reference_lap_time=89.0)
    fit.compounds = {
        "SOFT": CompoundFit("SOFT", base_pace=90.0, deg_rate=0.10, sample_size=20),
        "MEDIUM": CompoundFit("MEDIUM", base_pace=91.0, deg_rate=0.05, sample_size=20),
        "HARD": CompoundFit("HARD", base_pace=92.0, deg_rate=0.025, sample_size=20),
    }
    return fit


def test_noise_free_total_is_exact():
    model = _model()
    # One stint, 10 laps on SOFT, no stops, zero noise.
    strat = Strategy("test", [Stint("SOFT", 10)])
    outcome = simulate_strategy(model, strat, pit_loss=20.0, iterations=500, lap_noise=0.0)
    # predict subtracts the fuel effect (car gets quicker as fuel burns).
    expected = sum(
        90.0 + 0.10 * age - 0.03 * lap for lap, age in zip(range(1, 11), range(1, 11))
    )
    assert math.isclose(outcome.mean, expected, abs_tol=1e-6)
    # Zero noise => zero spread (modulo float rounding in the variance calc).
    assert outcome.std < 1e-9
    assert outcome.stops == 0


def test_pit_loss_applied_per_stop():
    model = _model()
    one_stop = Strategy("1stop", [Stint("SOFT", 25), Stint("HARD", 25)])
    out = simulate_strategy(model, one_stop, pit_loss=20.0, iterations=10, lap_noise=0.0)
    assert out.stops == 1
    # Two-stop adds exactly one more pit_loss for the same total laps cannot be
    # compared directly (different compounds), so just check the additive math:
    base_no_pit = simulate_strategy(
        model, one_stop, pit_loss=0.0, iterations=10, lap_noise=0.0
    )
    assert math.isclose(out.mean - base_no_pit.mean, 20.0, abs_tol=1e-6)


def test_determinism_same_seed():
    model = _model()
    strategies = [
        Strategy("A", [Stint("SOFT", 20), Stint("MEDIUM", 20)]),
        Strategy("B", [Stint("MEDIUM", 20), Stint("HARD", 20)]),
    ]
    r1 = run_simulation(model, strategies, pit_loss=21.0, iterations=1000, seed=123)
    r2 = run_simulation(model, strategies, pit_loss=21.0, iterations=1000, seed=123)
    for a, b in zip(r1, r2):
        assert np.array_equal(a.samples, b.samples)
        assert a.mean == b.mean


def test_determinism_independent_of_strategy_order():
    """Each strategy has an independent RNG stream, so a strategy's samples do
    not depend on its position in the list."""
    model = _model()
    a = Strategy("A", [Stint("SOFT", 20), Stint("MEDIUM", 20)])
    b = Strategy("B", [Stint("MEDIUM", 20), Stint("HARD", 20)])
    forward = run_simulation(model, [a, b], pit_loss=21.0, iterations=500, seed=7)
    reversed_ = run_simulation(model, [b, a], pit_loss=21.0, iterations=500, seed=7)
    # 'A' is index 0 in forward, index 1 in reversed; samples must match.
    a_fwd = next(o for o in forward if o.name == "A")
    a_rev = next(o for o in reversed_ if o.name == "A")
    assert np.array_equal(a_fwd.samples, a_rev.samples)


def test_different_seed_differs():
    model = _model()
    strat = [Strategy("A", [Stint("SOFT", 40)])]
    r1 = run_simulation(model, strat, pit_loss=20.0, iterations=500, seed=1)
    r2 = run_simulation(model, strat, pit_loss=20.0, iterations=500, seed=2)
    assert not np.array_equal(r1[0].samples, r2[0].samples)


def test_noise_increases_spread_but_not_mean_much():
    model = _model()
    strat = [Strategy("A", [Stint("SOFT", 40)])]
    noisy = run_simulation(model, strat, pit_loss=20.0, iterations=20000, seed=5, lap_noise=0.3)
    clean = run_simulation(model, strat, pit_loss=20.0, iterations=20000, seed=5, lap_noise=0.0)
    assert noisy[0].std > 0.5
    # Mean should be close to the deterministic value (large N).
    assert math.isclose(noisy[0].mean, clean[0].mean, abs_tol=0.2)


def test_undercut_window_math():
    model = _model()
    # Fresh SOFT (age 1) vs rival on aged HARD (age 25). Fresh should be quicker.
    res = undercut_window(
        model, "SOFT", "HARD", rival_tyre_age=25, pit_loss=20.0, race_lap=20
    )
    fresh = model.predict("SOFT", 1, 20)
    rival = model.predict("HARD", 25, 20)
    assert math.isclose(res["per_lap_gain"], round(rival - fresh, 3), abs_tol=1e-3)
    if res["per_lap_gain"] > 0:
        assert math.isclose(
            res["laps_to_break_even"], 20.0 / res["per_lap_gain"], rel_tol=1e-3
        )
