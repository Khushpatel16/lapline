"""Monte Carlo race-strategy simulator.

Given a fitted :class:`DegradationFit`, the race length, a pit-loss constant and
a per-lap noise level, we simulate a set of pit strategies many times and report
finishing-time distributions plus a ranking by expected (mean) race time.

Design notes
------------
* **Determinism.** With a fixed ``seed`` the output is fully reproducible. Each
  strategy gets its own independent RNG stream via ``SeedSequence(seed).spawn``,
  so a strategy's distribution does not depend on how many other strategies were
  submitted alongside it.
* **Per-lap model.** Lap *L* of a stint on ``compound`` with the tyre at age
  ``t`` has expected time ``model.predict(compound, t, L)``; we add i.i.d.
  Gaussian noise ``N(0, sigma)`` to each lap to represent traffic / variability.
* **Pit loss.** Added once per pit stop (``len(stints) - 1`` stops).
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np

from .degradation import DegradationFit


@dataclass
class Stint:
    compound: str
    laps: int


@dataclass
class Strategy:
    name: str
    stints: list[Stint]

    @property
    def total_laps(self) -> int:
        return sum(s.laps for s in self.stints)

    @property
    def stops(self) -> int:
        return max(0, len(self.stints) - 1)


@dataclass
class StrategyOutcome:
    name: str
    stops: int
    stints: list[Stint]
    samples: np.ndarray  # shape (iterations,)

    @property
    def mean(self) -> float:
        return float(self.samples.mean())

    @property
    def median(self) -> float:
        return float(np.median(self.samples))

    @property
    def std(self) -> float:
        return float(self.samples.std(ddof=1)) if len(self.samples) > 1 else 0.0

    def percentile(self, q: float) -> float:
        return float(np.percentile(self.samples, q))


def _deterministic_lap_times(model: DegradationFit, strategy: Strategy) -> np.ndarray:
    """Noise-free per-lap times for a strategy (length == total race laps)."""
    times: list[float] = []
    race_lap = 0
    for stint in strategy.stints:
        for tyre_age in range(1, stint.laps + 1):
            race_lap += 1
            times.append(model.predict(stint.compound, tyre_age, race_lap))
    return np.asarray(times, dtype=float)


def simulate_strategy(
    model: DegradationFit,
    strategy: Strategy,
    pit_loss: float,
    *,
    iterations: int = 2000,
    lap_noise: float = 0.25,
    rng: np.random.Generator | None = None,
) -> StrategyOutcome:
    """Simulate a single strategy and return its finishing-time samples."""
    if rng is None:
        rng = np.random.default_rng()
    base = _deterministic_lap_times(model, strategy)
    base_total = float(base.sum()) + pit_loss * strategy.stops
    if lap_noise <= 0:
        samples = np.full(iterations, base_total, dtype=float)
    else:
        # Sum of per-lap i.i.d. noise == N(0, sigma*sqrt(n_laps)); draw directly.
        noise_total = rng.normal(0.0, lap_noise * np.sqrt(len(base)), size=iterations)
        samples = base_total + noise_total
    return StrategyOutcome(
        name=strategy.name,
        stops=strategy.stops,
        stints=strategy.stints,
        samples=samples,
    )


def _strategy_stream(seed: int | None, strategy: Strategy) -> np.random.Generator:
    """A reproducible RNG stream derived from the base seed *and* the strategy's
    own content. This makes each strategy's distribution independent of the
    other strategies in the batch and of their ordering — only the seed and the
    strategy itself matter."""
    canonical = strategy.name + "|" + ";".join(f"{s.compound}:{s.laps}" for s in strategy.stints)
    entropy = zlib.crc32(canonical.encode()) & 0xFFFFFFFF
    return np.random.default_rng(np.random.SeedSequence([seed if seed is not None else 0, entropy]))


def run_simulation(
    model: DegradationFit,
    strategies: list[Strategy],
    pit_loss: float,
    *,
    iterations: int = 2000,
    lap_noise: float = 0.25,
    seed: int | None = 42,
) -> list[StrategyOutcome]:
    """Simulate every strategy with independent, reproducible RNG streams."""
    outcomes: list[StrategyOutcome] = []
    for strat in strategies:
        rng = _strategy_stream(seed, strat)
        outcomes.append(
            simulate_strategy(
                model,
                strat,
                pit_loss,
                iterations=iterations,
                lap_noise=lap_noise,
                rng=rng,
            )
        )
    return outcomes


def histogram(samples: np.ndarray, bins: int = 30) -> list[tuple[float, float, int]]:
    counts, edges = np.histogram(samples, bins=bins)
    return [
        (float(edges[i]), float(edges[i + 1]), int(counts[i])) for i in range(len(counts))
    ]


def undercut_window(
    model: DegradationFit,
    fresh_compound: str,
    rival_compound: str,
    rival_tyre_age: int,
    pit_loss: float,
    *,
    race_lap: int = 1,
    max_laps: int = 15,
) -> dict:
    """How an undercut plays out per the fitted model.

    Compares a car that pits NOW (taking the ``pit_loss`` hit and emerging on a
    fresh ``fresh_compound``) against a rival who stays out on ``rival_compound``
    aged ``rival_tyre_age``. Returns the per-lap pace advantage of the fresh tyre
    and how many laps are needed to claw back the pit-loss deficit.
    """
    fresh_lap = model.predict(fresh_compound, 1, race_lap)
    rival_lap = model.predict(rival_compound, rival_tyre_age, race_lap)
    per_lap_gain = rival_lap - fresh_lap  # positive => fresh tyre is quicker
    if per_lap_gain <= 0:
        laps_to_break_even: float | None = None
    else:
        laps_to_break_even = pit_loss / per_lap_gain
    # Cumulative net position after k laps (negative = still behind after the stop).
    net_by_lap = [
        round(-pit_loss + per_lap_gain * k, 3) for k in range(0, max_laps + 1)
    ]
    return {
        "fresh_compound": fresh_compound,
        "rival_compound": rival_compound,
        "rival_tyre_age": rival_tyre_age,
        "per_lap_gain": round(per_lap_gain, 3),
        "pit_loss": pit_loss,
        "laps_to_break_even": laps_to_break_even,
        "net_by_lap": net_by_lap,
        "undercut_viable": laps_to_break_even is not None and laps_to_break_even <= max_laps,
    }
