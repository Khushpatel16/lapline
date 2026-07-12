"""Tyre-degradation + fuel-correction model.

We fit a single joint linear model across all clean race laps:

    lap_time = sum_c  [compound == c] * (base_c + deg_c * tyre_age)
               + fuel_coeff * lap_number

* ``base_c``  – pace of compound *c* on a fresh tyre, with fuel burned to the
  reference (lap 0) — i.e. it folds the fuel effect into the intercept.
* ``deg_c``   – linear degradation (seconds lost per lap of tyre age) for *c*.
* ``fuel_coeff`` – seconds *gained* per race lap as fuel burns off (negative:
  later laps are quicker). We report the magnitude as ``fuel_effect_per_lap``.

The design matrix has one intercept column and one tyre-age column per compound,
plus one shared fuel/lap-number column, solved with ``numpy.linalg.lstsq``. This
is deliberately simple and explainable — the README documents the assumptions.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class CompoundFit:
    compound: str
    base_pace: float
    deg_rate: float
    sample_size: int
    r_squared: float | None = None


@dataclass
class DegradationFit:
    compounds: dict[str, CompoundFit] = field(default_factory=dict)
    fuel_effect_per_lap: float = 0.0
    reference_lap_time: float | None = None
    overall_r_squared: float | None = None

    def predict(self, compound: str, tyre_age: int, race_lap: int) -> float:
        """Predict a (noise-free) lap time for a compound at a given tyre age and
        race lap. Falls back to the mean of known compounds if unseen."""
        fit = self.compounds.get(compound)
        if fit is None:
            if not self.compounds:
                raise ValueError("Model has no fitted compounds")
            fit = max(self.compounds.values(), key=lambda c: c.sample_size)
        # base_pace is the fresh-tyre time at the race-start fuel reference (lap 0).
        # The car gets *quicker* as fuel burns, so we subtract the fuel effect for
        # the actual race lap, and add tyre degradation for the tyre's age.
        return fit.base_pace + fit.deg_rate * tyre_age - self.fuel_effect_per_lap * race_lap


def fit_degradation_model(
    laps: list[dict],
    *,
    min_samples_per_compound: int = 4,
) -> DegradationFit:
    """Fit the joint model from a list of lap dicts.

    Each lap dict must contain: ``compound`` (str), ``tyre_life`` (int),
    ``lap_number`` (int), ``lap_time`` (float seconds). Caller is responsible for
    pre-filtering to clean/accurate green-flag laps; we additionally drop rows
    with missing fields and obvious outliers (in/out laps, SC laps) via an IQR
    filter per compound.
    """
    rows = [
        lap
        for lap in laps
        if lap.get("compound")
        and lap.get("lap_time") is not None
        and lap.get("tyre_life") is not None
        and lap.get("lap_number") is not None
    ]
    if not rows:
        return DegradationFit()

    # Per-compound IQR outlier filter to remove SC/traffic/in-out laps.
    by_compound: dict[str, list[dict]] = {}
    for r in rows:
        by_compound.setdefault(str(r["compound"]).upper(), []).append(r)

    cleaned: list[dict] = []
    for comp, comp_rows in by_compound.items():
        times = np.array([r["lap_time"] for r in comp_rows], dtype=float)
        if len(times) >= 4:
            q1, q3 = np.percentile(times, [25, 75])
            iqr = q3 - q1
            hi = q3 + 1.5 * iqr
            lo = q1 - 1.5 * iqr
            comp_rows = [r for r in comp_rows if lo <= r["lap_time"] <= hi]
        cleaned.extend(comp_rows)

    compounds = sorted({str(r["compound"]).upper() for r in cleaned})
    compounds = [
        c
        for c in compounds
        if sum(1 for r in cleaned if str(r["compound"]).upper() == c) >= min_samples_per_compound
    ]
    if not compounds:
        # Not enough per-compound data: collapse to a single pseudo-compound.
        compounds = sorted({str(r["compound"]).upper() for r in cleaned})

    comp_index = {c: i for i, c in enumerate(compounds)}
    usable = [r for r in cleaned if str(r["compound"]).upper() in comp_index]
    if len(usable) < 3:
        return DegradationFit()

    n = len(usable)
    n_comp = len(compounds)
    # columns: [intercept_c for each compound][deg_c for each compound][fuel]
    X = np.zeros((n, 2 * n_comp + 1))
    y = np.zeros(n)
    for i, r in enumerate(usable):
        ci = comp_index[str(r["compound"]).upper()]
        X[i, ci] = 1.0  # compound intercept
        X[i, n_comp + ci] = float(r["tyre_life"])  # compound degradation slope
        X[i, 2 * n_comp] = float(r["lap_number"])  # shared fuel term
        y[i] = float(r["lap_time"])

    coeffs, _residuals, _rank, _sv = np.linalg.lstsq(X, y, rcond=None)
    fuel_coeff = float(coeffs[2 * n_comp])

    y_hat = X @ coeffs
    ss_res = float(np.sum((y - y_hat) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    overall_r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else None

    # fuel_effect_per_lap is reported as "seconds gained per lap as fuel burns".
    # The fitted coefficient is typically negative (later laps quicker), so we
    # negate it; predict() subtracts this, which reproduces fuel_coeff*race_lap
    # exactly regardless of the sign that was fitted.
    fit = DegradationFit(
        fuel_effect_per_lap=-fuel_coeff,
        reference_lap_time=float(np.min(y)),
        overall_r_squared=overall_r2,
    )
    for comp, ci in comp_index.items():
        base = float(coeffs[ci])
        deg = float(coeffs[n_comp + ci])
        comp_rows = [r for r in usable if str(r["compound"]).upper() == comp]
        # Per-compound R^2 against this compound's own rows.
        cy = np.array([r["lap_time"] for r in comp_rows], dtype=float)
        cyhat = np.array(
            [base + deg * r["tyre_life"] + fuel_coeff * r["lap_number"] for r in comp_rows]
        )
        css_res = float(np.sum((cy - cyhat) ** 2))
        css_tot = float(np.sum((cy - cy.mean()) ** 2))
        r2 = 1.0 - css_res / css_tot if css_tot > 0 else None
        fit.compounds[comp] = CompoundFit(
            compound=comp,
            base_pace=base,
            deg_rate=deg,
            sample_size=len(comp_rows),
            r_squared=r2,
        )
    return fit


def linear_trend(xs: list[float], ys: list[float]) -> tuple[float | None, float | None]:
    """Simple OLS slope/intercept for the degradation-curve overlay. Returns
    ``(slope, intercept)`` or ``(None, None)`` when underdetermined."""
    if len(xs) < 2:
        return None, None
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    if np.ptp(x) == 0:
        return None, None
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope), float(intercept)
