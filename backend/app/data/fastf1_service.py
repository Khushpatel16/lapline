"""FastF1 data-access layer.

Everything that touches FastF1 lives here. FastF1 is fully synchronous and slow
on a cold cache, so callers should invoke these helpers from a threadpool (see
``run_in_threadpool`` usage in the routers). Loaded ``Session`` objects are kept
in a small in-process LRU so repeated endpoints on the same session are cheap.
"""
from __future__ import annotations

import logging
import math
import threading
from collections import OrderedDict
from typing import Any

import numpy as np
import pandas as pd

import fastf1
from fastf1.core import Laps, Session

from ..cache.fastf1_cache import enable_fastf1_cache
from ..models.common import (
    DriverInfo,
    EventSummary,
    SessionMeta,
    SessionResultRow,
    SessionResultsResponse,
    SessionSummary,
)
from ..telemetry.sectors import build_sector_leaderboard
from ..models.telemetry import (
    CompareSummary,
    DeltaPoint,
    DriverRef,
    LapSummary,
    TelemetryChannels,
    TrackSegment,
)

logger = logging.getLogger("lapline.fastf1")

# DRS status codes that mean the flap is actually open (DRS active).
_DRS_ACTIVE_CODES = {10, 12, 14}

_SESSION_CODE_NAMES = {
    "FP1": "Practice 1",
    "FP2": "Practice 2",
    "FP3": "Practice 3",
    "Q": "Qualifying",
    "SQ": "Sprint Qualifying",
    "SS": "Sprint Shootout",
    "S": "Sprint",
    "R": "Race",
}


# --------------------------------------------------------------------------- #
# Small helpers                                                                #
# --------------------------------------------------------------------------- #
def _f(value: Any) -> float | None:
    """Coerce a possibly-NaN/NaT/Timedelta value to a JSON-safe float or None."""
    if value is None:
        return None
    if isinstance(value, pd.Timedelta):
        if pd.isna(value):
            return None
        return float(value.total_seconds())
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _s(value: Any) -> str | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    s = str(value)
    return s if s and s.lower() != "nan" else None


def _i(value: Any) -> int | None:
    f = _f(value)
    return int(f) if f is not None else None


def _hex_color(value: Any) -> str | None:
    s = _s(value)
    if not s:
        return None
    return s if s.startswith("#") else f"#{s}"


# --------------------------------------------------------------------------- #
# Session loading with an in-process LRU                                       #
# --------------------------------------------------------------------------- #
_session_lru: "OrderedDict[tuple, Session]" = OrderedDict()
_session_lock = threading.Lock()
_LRU_MAX = 6


def _load_session(
    year: int,
    event: str | int,
    session_code: str,
    *,
    telemetry: bool = False,
    weather: bool = False,
    laps: bool = True,
) -> Session:
    enable_fastf1_cache()
    key = (year, str(event).lower(), session_code.upper(), telemetry, weather, laps)
    with _session_lock:
        cached = _session_lru.get(key)
        if cached is not None:
            _session_lru.move_to_end(key)
            return cached

    session = fastf1.get_session(year, event, session_code)
    session.load(
        laps=laps,
        telemetry=telemetry,
        weather=weather,
        messages=False,
    )

    with _session_lock:
        _session_lru[key] = session
        _session_lru.move_to_end(key)
        while len(_session_lru) > _LRU_MAX:
            _session_lru.popitem(last=False)
    return session


def get_loaded_session(
    year: int, event: str | int, session_code: str, *, telemetry: bool = False
) -> Session:
    """Public entrypoint: load (or reuse) a session with laps + weather, plus
    telemetry when requested."""
    return _load_session(
        year, event, session_code, telemetry=telemetry, weather=True, laps=True
    )


# --------------------------------------------------------------------------- #
# Navigation: seasons / events / sessions / drivers                            #
# --------------------------------------------------------------------------- #
def list_events(year: int) -> list[EventSummary]:
    enable_fastf1_cache()
    schedule = fastf1.get_event_schedule(year, include_testing=False)
    events: list[EventSummary] = []
    for _, row in schedule.iterrows():
        event_date = row.get("EventDate")
        events.append(
            EventSummary(
                round_number=int(row.get("RoundNumber", 0) or 0),
                country=_s(row.get("Country")) or "",
                location=_s(row.get("Location")) or "",
                official_event_name=_s(row.get("OfficialEventName")) or "",
                event_name=_s(row.get("EventName")) or "",
                event_date=event_date.date().isoformat()
                if isinstance(event_date, pd.Timestamp) and pd.notna(event_date)
                else None,
                event_format=_s(row.get("EventFormat")),
                f1_api_support=bool(row.get("F1ApiSupport", True)),
            )
        )
    return [e for e in events if e.round_number > 0]


def list_sessions(year: int, event: str | int) -> list[SessionSummary]:
    enable_fastf1_cache()
    ev = fastf1.get_event(year, event)
    sessions: list[SessionSummary] = []
    for i in range(1, 6):
        name = ev.get(f"Session{i}")
        if not name or (isinstance(name, float) and pd.isna(name)):
            continue
        name = str(name)
        date = ev.get(f"Session{i}DateUtc")
        code = _session_name_to_code(name)
        sessions.append(
            SessionSummary(
                name=name,
                code=code,
                date=date.isoformat() if isinstance(date, pd.Timestamp) and pd.notna(date) else None,
            )
        )
    return sessions


def _session_name_to_code(name: str) -> str:
    n = name.lower()
    if "practice 1" in n:
        return "FP1"
    if "practice 2" in n:
        return "FP2"
    if "practice 3" in n:
        return "FP3"
    if "sprint qualifying" in n or "sprint shootout" in n:
        return "SQ"
    if "sprint" in n:
        return "S"
    if "qualifying" in n:
        return "Q"
    if "race" in n:
        return "R"
    return name


def _drivers_from_session(session: Session) -> list[DriverInfo]:
    drivers: list[DriverInfo] = []
    results = session.results
    if results is None or len(results) == 0:
        return drivers
    for _, row in results.iterrows():
        drivers.append(
            DriverInfo(
                driver_number=_s(row.get("DriverNumber")) or "",
                abbreviation=_s(row.get("Abbreviation")) or "",
                full_name=_s(row.get("FullName")) or _s(row.get("BroadcastName")) or "",
                first_name=_s(row.get("FirstName")),
                last_name=_s(row.get("LastName")),
                team_name=_s(row.get("TeamName")),
                team_color=_hex_color(row.get("TeamColor")),
                country_code=_s(row.get("CountryCode")),
                headshot_url=_s(row.get("HeadshotUrl")),
            )
        )
    # Drop entries with no abbreviation (rare data gaps).
    return [d for d in drivers if d.abbreviation]


def get_session_meta(year: int, event: str | int, session_code: str) -> SessionMeta:
    session = get_loaded_session(year, event, session_code)
    ev = session.event
    total_laps = getattr(session, "total_laps", None)
    return SessionMeta(
        year=year,
        event_name=_s(ev.get("EventName")) or str(event),
        session_name=_SESSION_CODE_NAMES.get(session_code.upper(), session.name),
        session_code=session_code.upper(),
        circuit_name=_s(ev.get("Location")),
        country=_s(ev.get("Country")),
        date=session.date.isoformat() if getattr(session, "date", None) is not None else None,
        total_laps=_i(total_laps),
        drivers=_drivers_from_session(session),
    )


def get_session_results(year: int, event: str | int, session_code: str) -> SessionResultsResponse:
    """Official session classification merged with each driver's fastest lap."""
    session = get_loaded_session(year, event, session_code)
    ev = session.event
    event_name = _s(ev.get("EventName")) or str(event)
    session_name = _SESSION_CODE_NAMES.get(session_code.upper(), session.name)

    best_laps: dict[str, float] = {}
    try:
        laps = session.laps
        if laps is not None and len(laps) > 0:
            for abbr in laps["Driver"].dropna().unique():
                try:
                    drv_laps = laps.pick_drivers(str(abbr))
                    if drv_laps is None or len(drv_laps) == 0:
                        continue
                    fastest = drv_laps.pick_fastest()
                    t = _f(fastest.get("LapTime")) if fastest is not None else None
                    if t is not None:
                        best_laps[str(abbr).upper()] = t
                except Exception:
                    continue
    except Exception as exc:
        logger.debug("Could not compute best laps for results: %s", exc)

    rows: list[SessionResultRow] = []
    results = session.results
    if results is not None and len(results) > 0:
        for _, row in results.iterrows():
            abbr = (_s(row.get("Abbreviation")) or "").upper()
            if not abbr:
                continue
            time_val = row.get("Time")
            time_or_gap: str | None = None
            if time_val is not None and not (isinstance(time_val, float) and pd.isna(time_val)):
                if isinstance(time_val, pd.Timedelta):
                    time_or_gap = str(time_val)
                else:
                    time_or_gap = str(time_val)
            rows.append(
                SessionResultRow(
                    position=_i(row.get("Position")) or len(rows) + 1,
                    driver=abbr,
                    full_name=_s(row.get("FullName")) or _s(row.get("BroadcastName")),
                    team_name=_s(row.get("TeamName")),
                    team_color=_hex_color(row.get("TeamColor")),
                    grid_position=_i(row.get("GridPosition")),
                    time_or_gap=time_or_gap,
                    status=_s(row.get("Status")),
                    points=_f(row.get("Points")),
                    best_lap_time=best_laps.get(abbr),
                )
            )

    return SessionResultsResponse(
        year=year,
        event_name=event_name,
        session_name=session_name,
        session_code=session_code.upper(),
        results=rows,
    )


def get_sector_leaderboard(year: int, event: str | int, session_code: str):
    """Best sector times per driver with session purple sectors and theoretical best."""
    session = get_loaded_session(year, event, session_code)
    ev = session.event
    event_name = _s(ev.get("EventName")) or str(event)
    session_name = _SESSION_CODE_NAMES.get(session_code.upper(), session.name)

    entries: list[dict] = []
    laps = session.laps
    if laps is None or len(laps) == 0:
        return build_sector_leaderboard(
            year=year,
            event_name=event_name,
            session_name=session_name,
            session_code=session_code.upper(),
            entries=[],
        )

    driver_info = {d.abbreviation: d for d in _drivers_from_session(session)}

    for abbr in laps["Driver"].dropna().unique():
        abbr = str(abbr).upper()
        try:
            drv_laps = laps.pick_drivers(abbr)
        except Exception:
            continue
        if drv_laps is None or len(drv_laps) == 0:
            continue

        accurate = drv_laps
        if "IsAccurate" in drv_laps.columns:
            accurate = drv_laps[drv_laps["IsAccurate"] == True]  # noqa: E712
            if len(accurate) == 0:
                accurate = drv_laps

        def best_col(name: str) -> float | None:
            if name not in accurate.columns:
                return None
            vals = accurate[name].dropna()
            if len(vals) == 0:
                return None
            times = [_f(v) for v in vals]
            times = [t for t in times if t is not None and t > 0]
            return min(times) if times else None

        info = driver_info.get(abbr)
        entries.append(
            {
                "driver": abbr,
                "full_name": info.full_name if info else None,
                "team_name": info.team_name if info else None,
                "team_color": info.team_color if info else None,
                "best_s1": best_col("Sector1Time"),
                "best_s2": best_col("Sector2Time"),
                "best_s3": best_col("Sector3Time"),
            }
        )

    return build_sector_leaderboard(
        year=year,
        event_name=event_name,
        session_name=session_name,
        session_code=session_code.upper(),
        entries=entries,
    )


def _driver_ref(session: Session, abbreviation: str) -> DriverRef:
    try:
        info = session.get_driver(abbreviation)
    except Exception:
        return DriverRef(abbreviation=abbreviation)
    return DriverRef(
        abbreviation=abbreviation,
        driver_number=_s(info.get("DriverNumber")),
        full_name=_s(info.get("FullName")),
        team_name=_s(info.get("TeamName")),
        team_color=_hex_color(info.get("TeamColor")),
    )


# --------------------------------------------------------------------------- #
# Laps                                                                         #
# --------------------------------------------------------------------------- #
def _lap_summary(row: pd.Series) -> LapSummary:
    return LapSummary(
        lap_number=_i(row.get("LapNumber")) or 0,
        driver=_s(row.get("Driver")) or "",
        lap_time=_f(row.get("LapTime")),
        sector1=_f(row.get("Sector1Time")),
        sector2=_f(row.get("Sector2Time")),
        sector3=_f(row.get("Sector3Time")),
        compound=_s(row.get("Compound")),
        tyre_life=_i(row.get("TyreLife")),
        stint=_i(row.get("Stint")),
        is_personal_best=bool(row.get("IsPersonalBest", False)) if pd.notna(row.get("IsPersonalBest")) else False,
        is_accurate=bool(row.get("IsAccurate", False)) if pd.notna(row.get("IsAccurate")) else False,
        pit_in=pd.notna(row.get("PitInTime")),
        pit_out=pd.notna(row.get("PitOutTime")),
        position=_i(row.get("Position")),
        speed_trap=_f(row.get("SpeedST")),
    )


def get_driver_laps(year: int, event: str | int, session_code: str, driver: str) -> dict:
    session = get_loaded_session(year, event, session_code)
    laps = session.laps.pick_drivers(driver)
    summaries = [_lap_summary(row) for _, row in laps.iterrows()]
    fastest_lap_number = None
    try:
        fastest = laps.pick_fastest()
        if fastest is not None and pd.notna(fastest.get("LapNumber")):
            fastest_lap_number = int(fastest["LapNumber"])
    except Exception:
        fastest_lap_number = None
    return {
        "driver": _driver_ref(session, driver).model_dump(),
        "fastest_lap_number": fastest_lap_number,
        "laps": [s.model_dump() for s in summaries],
    }


# --------------------------------------------------------------------------- #
# Telemetry extraction                                                         #
# --------------------------------------------------------------------------- #
def _pick_lap(laps: Laps, driver: str, lap_number: int | None):
    drv = laps.pick_drivers(driver)
    if drv is None or len(drv) == 0:
        raise ValueError(f"No laps found for driver {driver}")
    if lap_number is None:
        lap = drv.pick_fastest()
        if lap is None:
            raise ValueError(f"No valid fastest lap for driver {driver}")
        return lap
    match = drv[drv["LapNumber"] == lap_number]
    if len(match) == 0:
        raise ValueError(f"Driver {driver} has no lap number {lap_number}")
    return match.iloc[0]


def _lap_telemetry_frame(lap) -> pd.DataFrame:
    tel = lap.get_telemetry()
    if "Distance" not in tel.columns:
        tel = tel.add_distance()
    # time-since-lap-start in seconds, robust to whatever Time reference FastF1 uses
    if "Time" in tel.columns:
        t0 = tel["Time"].iloc[0]
        tel = tel.assign(_t=(tel["Time"] - t0).dt.total_seconds())
    else:  # pragma: no cover - Time should always exist
        tel = tel.assign(_t=np.linspace(0, 1, len(tel)))
    return tel


def get_lap_telemetry(
    year: int, event: str | int, session_code: str, driver: str, lap_number: int | None
) -> TelemetryChannels:
    session = get_loaded_session(year, event, session_code, telemetry=True)
    lap = _pick_lap(session.laps, driver, lap_number)
    tel = _lap_telemetry_frame(lap)
    return _channels_from_frame(tel, driver, lap)


def _channels_from_frame(tel: pd.DataFrame, driver: str, lap) -> TelemetryChannels:
    def col(name: str, default=0.0):
        if name in tel.columns:
            return tel[name].fillna(default).tolist()
        return [default] * len(tel)

    drs_raw = tel["DRS"].fillna(0).astype(int).tolist() if "DRS" in tel.columns else [0] * len(tel)
    brake_col = tel["Brake"] if "Brake" in tel.columns else pd.Series([0] * len(tel))
    # Brake may be boolean or 0-100; normalise to 0/1.
    brake = [1.0 if bool(b) else 0.0 for b in brake_col.fillna(False).tolist()] if brake_col.dtype == bool else [
        _f(b) or 0.0 for b in brake_col.fillna(0).tolist()
    ]

    return TelemetryChannels(
        driver=driver,
        lap_number=_i(lap.get("LapNumber")) or 0,
        lap_time=_f(lap.get("LapTime")),
        compound=_s(lap.get("Compound")),
        distance=[float(d) for d in tel["Distance"].tolist()],
        speed=[float(v) for v in col("Speed")],
        throttle=[float(v) for v in col("Throttle")],
        brake=brake,
        gear=[int(v) for v in (tel["nGear"].fillna(0).astype(int).tolist() if "nGear" in tel.columns else [0] * len(tel))],
        rpm=[float(v) for v in col("RPM")],
        drs=drs_raw,
        drs_active=[code in _DRS_ACTIVE_CODES for code in drs_raw],
        time=[float(t) for t in tel["_t"].tolist()],
        x=[float(v) for v in col("X")] if "X" in tel.columns else [],
        y=[float(v) for v in col("Y")] if "Y" in tel.columns else [],
    )


# --------------------------------------------------------------------------- #
# Delta time + track dominance (the signature visual)                          #
# --------------------------------------------------------------------------- #
def _interp_grid(tel: pd.DataFrame, grid: np.ndarray, column: str) -> np.ndarray:
    dist = tel["Distance"].to_numpy(dtype=float)
    vals = tel[column].to_numpy(dtype=float)
    # Ensure strictly increasing distance for np.interp.
    order = np.argsort(dist)
    dist, vals = dist[order], vals[order]
    uniq = np.concatenate(([True], np.diff(dist) > 0))
    return np.interp(grid, dist[uniq], vals[uniq])


def compute_comparison(
    year: int,
    event: str | int,
    session_code: str,
    driver_a: str,
    driver_b: str,
    lap_a: int | None,
    lap_b: int | None,
    minisectors: int = 25,
    points: int = 600,
) -> dict:
    """Compute the full head-to-head payload: aligned channels, cumulative delta,
    and the track-dominance minisector map. ``driver_a`` is the reference lap."""
    session = get_loaded_session(year, event, session_code, telemetry=True)
    lp_a = _pick_lap(session.laps, driver_a, lap_a)
    lp_b = _pick_lap(session.laps, driver_b, lap_b)
    tel_a = _lap_telemetry_frame(lp_a)
    tel_b = _lap_telemetry_frame(lp_b)

    ch_a = _channels_from_frame(tel_a, driver_a, lp_a)
    ch_b = _channels_from_frame(tel_b, driver_b, lp_b)

    # Common distance grid bounded by the shorter trace so we never extrapolate.
    max_dist = float(min(tel_a["Distance"].max(), tel_b["Distance"].max()))
    grid = np.linspace(0.0, max_dist, points)

    t_a = _interp_grid(tel_a, grid, "_t")
    t_b = _interp_grid(tel_b, grid, "_t")
    delta = t_b - t_a  # cumulative time (compare - reference); >0 means B is slower

    delta_points = [
        DeltaPoint(distance=float(d), delta=float(dl)) for d, dl in zip(grid, delta)
    ]

    # Track geometry from the reference lap.
    x_grid = _interp_grid(tel_a, grid, "X") if "X" in tel_a.columns else np.zeros_like(grid)
    y_grid = _interp_grid(tel_a, grid, "Y") if "Y" in tel_a.columns else np.zeros_like(grid)

    segments: list[TrackSegment] = []
    a_wins = b_wins = 0
    edges = np.linspace(0, len(grid) - 1, minisectors + 1).astype(int)
    for seg_idx in range(minisectors):
        i0, i1 = edges[seg_idx], edges[seg_idx + 1]
        if i1 <= i0:
            continue
        dur_a = float(t_a[i1] - t_a[i0])
        dur_b = float(t_b[i1] - t_b[i0])
        winner = driver_a if dur_a <= dur_b else driver_b
        if winner == driver_a:
            a_wins += 1
        else:
            b_wins += 1
        pts = [[float(x_grid[i]), float(y_grid[i])] for i in range(i0, i1 + 1)]
        segments.append(
            TrackSegment(
                index=seg_idx,
                points=pts,
                winner=winner,
                time_a=dur_a,
                time_b=dur_b,
                delta=dur_b - dur_a,
            )
        )

    summary = CompareSummary(
        reference_lap_time=ch_a.lap_time,
        compare_lap_time=ch_b.lap_time,
        gap=(ch_b.lap_time - ch_a.lap_time)
        if (ch_a.lap_time is not None and ch_b.lap_time is not None)
        else None,
        reference_top_speed=max(ch_a.speed) if ch_a.speed else None,
        compare_top_speed=max(ch_b.speed) if ch_b.speed else None,
        reference_minisectors_won=a_wins,
        compare_minisectors_won=b_wins,
    )

    ev = session.event
    return {
        "year": year,
        "session_code": session_code.upper(),
        "event_name": _s(ev.get("EventName")) or str(event),
        "reference": ch_a.model_dump(),
        "compare": ch_b.model_dump(),
        "reference_driver": _driver_ref(session, driver_a).model_dump(),
        "compare_driver": _driver_ref(session, driver_b).model_dump(),
        "delta": [d.model_dump() for d in delta_points],
        "track_segments": [s.model_dump() for s in segments],
        "minisector_count": len(segments),
        "summary": summary.model_dump(),
    }
