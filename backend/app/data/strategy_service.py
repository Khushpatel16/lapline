"""Bridges FastF1 race data to the strategy models.

Extracts clean stint/lap data, builds the tyre & pit-strategy analysis payload,
and fits the :class:`DegradationFit` that powers the Monte Carlo simulator.
"""
from __future__ import annotations

import logging

import pandas as pd

from ..models.strategy import (
    CompoundDegradation,
    CompoundModel,
    DegradationPoint,
    PitStop,
    StintInfo,
    StrategyModel,
    UndercutPair,
)
from ..strategy.degradation import DegradationFit, fit_degradation_model, linear_trend
from ..strategy.pitloss import estimate_pit_loss
from .fastf1_service import _f, _i, _s, get_loaded_session

logger = logging.getLogger("lapline.strategy")


def _lap_records(session) -> list[dict]:
    """All laps as plain dicts (used for pit-loss + diagnostics)."""
    out: list[dict] = []
    for _, row in session.laps.iterrows():
        out.append(
            {
                "driver": _s(row.get("Driver")),
                "lap_number": _i(row.get("LapNumber")),
                "lap_time": _f(row.get("LapTime")),
                "compound": _s(row.get("Compound")),
                "tyre_life": _i(row.get("TyreLife")),
                "stint": _i(row.get("Stint")),
                "pit_in": pd.notna(row.get("PitInTime")),
                "pit_out": pd.notna(row.get("PitOutTime")),
                "is_accurate": bool(row.get("IsAccurate", False))
                if pd.notna(row.get("IsAccurate"))
                else False,
            }
        )
    return out


def _clean_fit_records(records: list[dict]) -> list[dict]:
    """Green-flag, on-track laps suitable for fitting degradation."""
    return [
        r
        for r in records
        if r["lap_time"] is not None
        and r["compound"]
        and r["tyre_life"] is not None
        and r["lap_number"] is not None
        and not r["pit_in"]
        and not r["pit_out"]
        and r["is_accurate"]
    ]


def get_stint_analysis(year: int, event: str | int, session_code: str = "R") -> dict:
    session = get_loaded_session(year, event, session_code)
    records = _lap_records(session)
    fit_records = _clean_fit_records(records)

    # --- Stints -----------------------------------------------------------
    stints: list[StintInfo] = []
    laps_df = session.laps
    if len(laps_df):
        grouped = laps_df.groupby(["Driver", "Stint"], dropna=True)
        for (driver, stint_no), grp in grouped:
            if pd.isna(stint_no):
                continue
            compound = grp["Compound"].dropna()
            compound_val = _s(compound.mode().iloc[0]) if len(compound) else None
            valid_times = [
                _f(t)
                for t, pin, pout in zip(grp["LapTime"], grp["PitInTime"], grp["PitOutTime"])
                if pd.notna(t) and not pd.notna(pin) and not pd.notna(pout)
            ]
            valid_times = [t for t in valid_times if t is not None]
            stints.append(
                StintInfo(
                    driver=str(driver),
                    stint_number=int(stint_no),
                    compound=compound_val or "UNKNOWN",
                    start_lap=int(grp["LapNumber"].min()),
                    end_lap=int(grp["LapNumber"].max()),
                    lap_count=int(len(grp)),
                    avg_lap_time=round(sum(valid_times) / len(valid_times), 3)
                    if valid_times
                    else None,
                )
            )
    stints.sort(key=lambda s: (s.driver, s.stint_number))

    # --- Degradation curves per compound ----------------------------------
    by_compound: dict[str, list[DegradationPoint]] = {}
    for r in fit_records:
        comp = str(r["compound"]).upper()
        by_compound.setdefault(comp, []).append(
            DegradationPoint(
                tyre_life=r["tyre_life"],
                lap_time=round(r["lap_time"], 3),
                driver=r["driver"] or "",
                lap_number=r["lap_number"],
            )
        )
    degradation: list[CompoundDegradation] = []
    for comp, pts in sorted(by_compound.items()):
        slope, intercept = linear_trend(
            [p.tyre_life for p in pts], [p.lap_time for p in pts]
        )
        degradation.append(
            CompoundDegradation(
                compound=comp,
                points=sorted(pts, key=lambda p: p.tyre_life),
                slope=round(slope, 4) if slope is not None else None,
                intercept=round(intercept, 3) if intercept is not None else None,
                sample_size=len(pts),
            )
        )

    # --- Pit stops --------------------------------------------------------
    pit_stops: list[PitStop] = []
    by_driver: dict[str, list[dict]] = {}
    for r in records:
        if r["driver"]:
            by_driver.setdefault(r["driver"], []).append(r)
    for driver, dl in by_driver.items():
        dl_sorted = sorted(dl, key=lambda x: x["lap_number"] or 0)
        for i, lap in enumerate(dl_sorted):
            if lap["pit_in"]:
                after = None
                for nxt in dl_sorted[i + 1 :]:
                    if nxt["compound"]:
                        after = nxt["compound"]
                        break
                pit_stops.append(
                    PitStop(
                        driver=driver,
                        lap=lap["lap_number"] or 0,
                        compound_before=lap["compound"],
                        compound_after=after,
                    )
                )
    pit_stops.sort(key=lambda p: (p.lap, p.driver))

    pit_loss = estimate_pit_loss(records)
    total_laps = _i(getattr(session, "total_laps", None))

    return {
        "year": year,
        "session_code": session_code.upper(),
        "event_name": _s(session.event.get("EventName")) or str(event),
        "total_laps": total_laps,
        "stints": [s.model_dump() for s in stints],
        "degradation": [d.model_dump() for d in degradation],
        "pit_stops": [p.model_dump() for p in pit_stops],
        "pit_loss_estimate": round(pit_loss, 2) if pit_loss is not None else None,
    }


def build_degradation_fit(
    year: int, event: str | int, session_code: str = "R"
) -> tuple[DegradationFit, int, str, float | None]:
    """Fit the degradation model and return (fit, total_laps, event_name, pit_loss)."""
    session = get_loaded_session(year, event, session_code)
    records = _lap_records(session)
    fit = fit_degradation_model(_clean_fit_records(records))
    total_laps = _i(getattr(session, "total_laps", None)) or _infer_total_laps(records)
    pit_loss = estimate_pit_loss(records)
    event_name = _s(session.event.get("EventName")) or str(event)
    return fit, total_laps, event_name, pit_loss


def _infer_total_laps(records: list[dict]) -> int:
    laps = [r["lap_number"] for r in records if r["lap_number"]]
    return max(laps) if laps else 0


def strategy_model_payload(
    fit: DegradationFit,
    year: int,
    event_name: str,
    session_code: str,
    total_laps: int,
    pit_loss: float,
    lap_noise: float,
) -> dict:
    return StrategyModel(
        year=year,
        session_code=session_code.upper(),
        event_name=event_name,
        total_laps=total_laps,
        compounds=[
            CompoundModel(
                compound=c.compound,
                base_pace=round(c.base_pace, 3),
                deg_rate=round(c.deg_rate, 4),
                sample_size=c.sample_size,
                r_squared=round(c.r_squared, 3) if c.r_squared is not None else None,
            )
            for c in fit.compounds.values()
        ],
        fuel_effect_per_lap=round(fit.fuel_effect_per_lap, 4),
        pit_loss=round(pit_loss, 2),
        base_lap_noise=round(lap_noise, 3),
        reference_lap_time=round(fit.reference_lap_time, 3)
        if fit.reference_lap_time is not None
        else None,
    ).model_dump()


def get_undercut_analysis(year: int, event: str | int, session_code: str = "R") -> dict:
    """Pairwise undercut/overcut outcomes for drivers whose first pit laps differ.

    For each pair where one driver pitted before the other, we compute the net
    time swing across the window between the two stops, using each driver's own
    lap times. A positive ``net_gain_a`` means driver A gained on B by pitting
    when they did.
    """
    session = get_loaded_session(year, event, session_code)
    records = _lap_records(session)

    by_driver: dict[str, list[dict]] = {}
    for r in records:
        if r["driver"] and r["lap_time"] is not None:
            by_driver.setdefault(r["driver"], []).append(r)

    first_pit: dict[str, int] = {}
    lap_time_map: dict[str, dict[int, float]] = {}
    for driver, dl in by_driver.items():
        dl_sorted = sorted(dl, key=lambda x: x["lap_number"] or 0)
        lap_time_map[driver] = {r["lap_number"]: r["lap_time"] for r in dl_sorted}
        for r in dl_sorted:
            if r["pit_in"]:
                first_pit[driver] = r["lap_number"]
                break

    drivers = sorted(first_pit.keys())
    pairs: list[UndercutPair] = []
    for i in range(len(drivers)):
        for j in range(i + 1, len(drivers)):
            a, b = drivers[i], drivers[j]
            la, lb = first_pit[a], first_pit[b]
            if la == lb:
                continue
            early, late = (a, b) if la < lb else (b, a)
            le, ll = first_pit[early], first_pit[late]
            # Compare cumulative lap time over the window [early_pit, late_pit+1].
            window = range(le, ll + 2)
            t_early = sum(
                lap_time_map[early].get(n, 0.0)
                for n in window
                if n in lap_time_map[early]
            )
            t_late = sum(
                lap_time_map[late].get(n, 0.0) for n in window if n in lap_time_map[late]
            )
            # net gain for the EARLY stopper = how much less time they took.
            net_early = round(t_late - t_early, 2)
            if la < lb:
                net_gain_a = net_early
            else:
                net_gain_a = -net_early
            verdict = _undercut_verdict(early, late, net_early)
            pairs.append(
                UndercutPair(
                    driver_a=a,
                    driver_b=b,
                    a_pit_lap=la,
                    b_pit_lap=lb,
                    net_gain_a=net_gain_a,
                    verdict=verdict,
                )
            )
    # Keep the most decisive swings first.
    pairs.sort(key=lambda p: abs(p.net_gain_a or 0), reverse=True)
    return {
        "year": year,
        "session_code": session_code.upper(),
        "event_name": _s(session.event.get("EventName")) or str(event),
        "pairs": [p.model_dump() for p in pairs[:40]],
    }


def _undercut_verdict(early: str, late: str, net_early: float) -> str:
    if abs(net_early) < 0.3:
        return f"{early} and {late} pit timing roughly neutral"
    if net_early > 0:
        return f"{early} undercut {late} by {abs(net_early):.1f}s"
    return f"{late} overcut {early} by {abs(net_early):.1f}s"
