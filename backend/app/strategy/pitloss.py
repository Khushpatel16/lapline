"""Pit-lane time-loss estimation.

The "pit loss" is how much slower a pit lap (in-lap + stop + out-lap) is than
two normal racing laps. We estimate it empirically from the race:

    pit_loss ≈ median over stops of [ (in_lap - ref) + (out_lap - ref) ]

where ``ref`` is the driver's representative green-lap time (median of their
clean laps). This captures the pit-lane delta plus the stationary time. It is a
robust, explainable estimate; the user can always override it in the simulator.
"""
from __future__ import annotations

import numpy as np


def estimate_pit_loss(
    laps: list[dict],
    *,
    fallback: float = 22.0,
) -> float | None:
    """Estimate circuit pit-loss (seconds) from lap data.

    Each lap dict needs: ``driver``, ``lap_number``, ``lap_time``, ``pit_in``
    (bool), ``pit_out`` (bool). Returns ``None`` only when there are zero usable
    pit events *and* no laps at all; otherwise returns the estimate or
    ``fallback``.
    """
    by_driver: dict[str, list[dict]] = {}
    for lap in laps:
        if lap.get("lap_time") is None or lap.get("driver") is None:
            continue
        by_driver.setdefault(lap["driver"], []).append(lap)

    if not by_driver:
        return None

    deltas: list[float] = []
    for driver, dl in by_driver.items():
        dl_sorted = sorted(dl, key=lambda x: x.get("lap_number") or 0)
        times = np.array([x["lap_time"] for x in dl_sorted], dtype=float)
        # Representative green-lap time: median of laps that are neither in nor out.
        green = np.array(
            [
                x["lap_time"]
                for x in dl_sorted
                if not x.get("pit_in") and not x.get("pit_out")
            ],
            dtype=float,
        )
        if len(green) < 3:
            continue
        ref = float(np.median(green))
        for i, lap in enumerate(dl_sorted):
            if lap.get("pit_in"):
                in_delta = lap["lap_time"] - ref
                out_delta = 0.0
                # The very next lap is usually the out-lap.
                if i + 1 < len(dl_sorted) and dl_sorted[i + 1].get("pit_out"):
                    out_delta = dl_sorted[i + 1]["lap_time"] - ref
                total = in_delta + out_delta
                # Guard against SC/red-flag distortions (cap to a sane window).
                if 5.0 <= total <= 60.0:
                    deltas.append(total)

    if not deltas:
        return fallback
    return float(np.median(deltas))
