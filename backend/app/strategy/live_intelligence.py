"""Explainable race-decision heuristics for live and replay snapshots.

This first model is intentionally transparent. Every alert exposes the timing
facts that triggered it, and uncertainty is explicit. It is a strong baseline
for later historical calibration rather than a black-box claim of team-grade
prediction.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from ..models.live import (
    LiveDriverState,
    LiveInsight,
    LiveIntelligence,
    LiveWeather,
    LiveWhatIfResponse,
    RaceControlState,
    RejoinProjection,
)

DEFAULT_PIT_LOSS = 22.0
_CLIFF_AGE = {"SOFT": 18, "MEDIUM": 28, "HARD": 40, "INTERMEDIATE": 26, "WET": 34}
_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "info": 3}


def _number(value: float | str | None) -> float | None:
    try:
        if value is None or (isinstance(value, str) and value.upper() == "LAP"):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _driver_name(driver: LiveDriverState) -> str:
    return driver.abbreviation or f"Car {driver.driver_number}"


def project_rejoin(
    driver: LiveDriverState,
    field: Iterable[LiveDriverState],
    pit_loss: float = DEFAULT_PIT_LOSS,
    *,
    pit_in_laps: int = 0,
) -> RejoinProjection:
    field_rows = list(field)
    current_gap = _number(driver.gap_to_leader)
    if current_gap is None and driver.position == 1:
        current_gap = 0.0
    if current_gap is None:
        return RejoinProjection(
            driver_number=driver.driver_number,
            current_position=driver.position,
            projected_position=None,
            pit_loss_seconds=pit_loss,
            traffic_risk="high",
        )

    # Extending a few laps costs a small tyre-age dependent amount. This is a
    # conservative heuristic until circuit-specific live calibration is ready.
    age_cost = max(0.0, float((driver.tyre_age or 0) - 12)) * 0.035 * pit_in_laps
    projected_gap = current_gap + pit_loss + age_cost
    comparable: list[tuple[float, LiveDriverState]] = []
    for rival in field_rows:
        if rival.driver_number == driver.driver_number:
            continue
        rival_gap = _number(rival.gap_to_leader)
        if rival_gap is None and rival.position == 1:
            rival_gap = 0.0
        if rival_gap is not None:
            comparable.append((rival_gap, rival))
    # A position-only feed cannot support a credible pit rejoin prediction.
    # Refuse to manufacture precision until enough interval data is present.
    positioned_rivals = sum(
        rival.driver_number != driver.driver_number and rival.position is not None
        for rival in field_rows
    )
    minimum_comparables = min(5, max(2, positioned_rivals))
    if len(comparable) < minimum_comparables:
        return RejoinProjection(
            driver_number=driver.driver_number,
            current_position=driver.position,
            projected_position=None,
            pit_loss_seconds=pit_loss,
            traffic_risk="high",
        )
    projected_position = 1 + sum(1 for gap, _ in comparable if gap < projected_gap)
    traffic = [
        rival.driver_number
        for gap, rival in comparable
        if projected_gap - 2.0 <= gap <= projected_gap + 3.0
    ]
    risk = "high" if len(traffic) >= 2 else "medium" if traffic else "low"
    return RejoinProjection(
        driver_number=driver.driver_number,
        current_position=driver.position,
        projected_position=projected_position,
        pit_loss_seconds=round(pit_loss + age_cost, 2),
        rejoins_between=traffic[:4],
        traffic_risk=risk,
    )


def build_live_intelligence(
    drivers: list[LiveDriverState],
    *,
    weather: LiveWeather | None = None,
    race_control: RaceControlState | None = None,
    pit_loss: float = DEFAULT_PIT_LOSS,
    timestamp: str | None = None,
) -> LiveIntelligence:
    insights: list[LiveInsight] = []
    ordered = sorted(
        (driver for driver in drivers if driver.position is not None),
        key=lambda driver: driver.position or 999,
    )
    by_number = {driver.driver_number: driver for driver in ordered}

    if race_control and any(
        token in f"{race_control.flag} {race_control.message}".upper()
        for token in ("SAFETY CAR", "VSC", "RED FLAG")
    ):
        label = race_control.flag or race_control.category or "Race control"
        insights.append(
            LiveInsight(
                id=f"control-{race_control.lap_number}-{label}",
                kind="race-control",
                severity="critical",
                title=f"{label}: strategy reset",
                summary=race_control.message,
                confidence=99,
                evidence=["Official race-control message from the timing feed"],
                action="Re-run every pit decision under the reduced time-loss window.",
            )
        )

    if weather and weather.rainfall:
        insights.append(
            LiveInsight(
                id="weather-rain",
                kind="weather",
                severity="critical",
                title="Rain is now being reported",
                summary="The dry-tyre crossover can move faster than lap-time charts reveal.",
                confidence=98,
                evidence=[
                    f"Track {weather.track_temperature or '—'}°C",
                    f"Humidity {weather.humidity or '—'}%",
                ],
                action="Watch sector deltas and pit-lane traffic before committing.",
            )
        )

    battles = 0
    for follower in ordered:
        if not follower.position or follower.position <= 1:
            continue
        leader = next(
            (candidate for candidate in ordered if candidate.position == follower.position - 1),
            None,
        )
        if leader is None:
            continue
        interval = _number(follower.interval)
        if interval is None:
            follower_gap = _number(follower.gap_to_leader)
            leader_gap = _number(leader.gap_to_leader) or 0.0
            interval = follower_gap - leader_gap if follower_gap is not None else None
        if interval is None or interval < 0 or interval > 3.2:
            continue
        battles += 1
        follower_name = _driver_name(follower)
        leader_name = _driver_name(leader)
        tyre_offset = (leader.tyre_age or 0) - (follower.tyre_age or 0)
        if interval <= 1.05:
            severity = "high"
            kind = "attack"
            title = f"{follower_name} is in striking range of {leader_name}"
            summary = (
                f"The gap is {interval:.2f}s"
                + (" with DRS active." if (follower.drs or 0) >= 10 else ".")
            )
            action = "This is the battle most likely to change position next."
            confidence = 88 if (follower.drs or 0) >= 10 else 78
        else:
            severity = "medium"
            kind = "undercut"
            title = f"Decision window: {follower_name} vs {leader_name}"
            summary = (
                f"{follower_name} is {interval:.2f}s back and within a plausible "
                "undercut setup range."
            )
            action = "Compare pit-now rejoin traffic before the gap stretches."
            confidence = 68
        evidence = [f"Interval {interval:.2f}s"]
        if tyre_offset:
            evidence.append(
                f"{follower_name} tyre advantage {tyre_offset:+d} laps"
            )
            confidence = min(94, confidence + min(abs(tyre_offset), 8))
        insights.append(
            LiveInsight(
                id=f"{kind}-{follower.driver_number}-{leader.driver_number}",
                kind=kind,
                severity=severity,
                title=title,
                summary=summary,
                confidence=confidence,
                driver_numbers=[follower.driver_number, leader.driver_number],
                evidence=evidence,
                action=action,
            )
        )

    for driver in ordered:
        compound = (driver.compound or "").upper()
        age = driver.tyre_age
        cliff = _CLIFF_AGE.get(compound)
        if age is None or cliff is None:
            continue
        temperature_adjustment = (
            -2 if weather and (weather.track_temperature or 0) >= 43 else 0
        )
        remaining = cliff + temperature_adjustment - age
        if remaining <= 3:
            name = _driver_name(driver)
            insights.append(
                LiveInsight(
                    id=f"cliff-{driver.driver_number}-{compound}",
                    kind="tyre-cliff",
                    severity="high" if remaining <= 0 else "medium",
                    title=f"{name} is at the {compound.lower()} cliff window",
                    summary=(
                        f"Public-data baseline puts this tyre near its high-degradation "
                        f"window ({age} laps old)."
                    ),
                    confidence=64 if remaining > 0 else 72,
                    driver_numbers=[driver.driver_number],
                    evidence=[
                        f"Tyre age {age} laps",
                        f"Baseline cliff {cliff + temperature_adjustment} laps",
                    ],
                    action="Use the next clean lap delta to confirm before calling a stop.",
                )
            )

    projections = [
        project_rejoin(driver, ordered, pit_loss)
        for driver in ordered[:10]
    ]
    for projection in projections:
        driver = by_number.get(projection.driver_number)
        if (
            driver
            and projection.current_position
            and projection.projected_position
            and projection.projected_position <= projection.current_position
        ):
            insights.append(
                LiveInsight(
                    id=f"free-stop-{driver.driver_number}",
                    kind="pit-window",
                    severity="high",
                    title=f"{_driver_name(driver)} has a free-stop window",
                    summary=(
                        f"A nominal stop projects P{projection.projected_position}, "
                        "without losing track position."
                    ),
                    confidence=74,
                    driver_numbers=[driver.driver_number],
                    evidence=[
                        f"Estimated pit loss {projection.pit_loss_seconds:.1f}s",
                        f"Traffic risk {projection.traffic_risk}",
                    ],
                    action="The window can close as gaps compress.",
                )
            )

    insights.sort(
        key=lambda item: (_SEVERITY_ORDER.get(item.severity, 9), -item.confidence)
    )
    interval_count = sum(_number(driver.interval) is not None for driver in ordered)
    data_quality = (
        "high"
        if len(ordered) >= 16 and interval_count >= 12
        else "medium"
        if len(ordered) >= 10 and interval_count >= 5
        else "limited"
    )
    headline = (
        insights[0].title
        if insights
        else "No high-confidence decision window is open right now"
    )
    return LiveIntelligence(
        headline=headline,
        generated_at=timestamp or datetime.now(timezone.utc).isoformat(),
        insights=insights[:12],
        rejoin_projections=projections,
        battles_detected=battles,
        data_quality=data_quality,
    )


def run_live_what_if(
    drivers: list[LiveDriverState],
    driver_number: int,
    *,
    pit_in_laps: int,
    compound: str | None,
    pit_loss: float = DEFAULT_PIT_LOSS,
) -> LiveWhatIfResponse:
    driver = next(
        (candidate for candidate in drivers if candidate.driver_number == driver_number),
        None,
    )
    if driver is None:
        raise ValueError("driver_not_found")
    projection = project_rejoin(
        driver, drivers, pit_loss, pit_in_laps=pit_in_laps
    )
    name = _driver_name(driver)
    when = "now" if pit_in_laps == 0 else f"in {pit_in_laps} lap{'s' if pit_in_laps != 1 else ''}"
    if projection.projected_position is None:
        verdict = f"Not enough interval data to project {name}'s rejoin."
        confidence = 35
    else:
        positions_lost = max(
            0, projection.projected_position - (projection.current_position or 0)
        )
        verdict = (
            f"Pit {when}: projected P{projection.projected_position}"
            + (f", losing {positions_lost} position{'s' if positions_lost != 1 else ''}."
               if positions_lost else ", holding track position.")
        )
        confidence = 72 if projection.traffic_risk == "low" else 61
    return LiveWhatIfResponse(
        driver_number=driver_number,
        current_position=driver.position,
        projected_rejoin_position=projection.projected_position,
        pit_in_laps=pit_in_laps,
        compound=compound.upper() if compound else None,
        estimated_time_loss=projection.pit_loss_seconds,
        traffic_risk=projection.traffic_risk,
        rejoins_between=projection.rejoins_between,
        verdict=verdict,
        confidence=confidence,
        assumptions=[
            f"Green-flag pit loss {pit_loss:.1f}s",
            "Rivals hold current pace and track order",
            "No safety car, weather change, or pit delay",
        ],
    )
