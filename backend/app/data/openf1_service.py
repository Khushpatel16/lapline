"""OpenF1 REST client for live mode.

OpenF1 (https://openf1.org) exposes near-real-time timing. Historical data
(2023+) is free; the genuine live feed needs a paid key but is mirrored a short
time later, so this works for "just-finished" and demo sessions too.

Everything here is async (httpx). The poll loop in the live router calls
``build_snapshot`` on an interval and streams the result over a WebSocket.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, TypeVar

import httpx

from ..config import get_settings
from ..models.live import (
    GapHistoryPoint,
    LiveDriverState,
    LiveMeeting,
    LiveSession,
    LiveSnapshot,
    LiveWeather,
    RaceControlState,
)
from ..strategy.live_intelligence import build_live_intelligence

logger = logging.getLogger("lapline.openf1")
GAP_HISTORY_POINTS_PER_DRIVER = 180
T = TypeVar("T")


def _now_iso(offset_seconds: float = 0.0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=offset_seconds)).isoformat()


def _to_float(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _sample_evenly(items: list[T], limit: int) -> list[T]:
    """Preserve both ends while bounding dense public timing streams."""
    if len(items) <= limit:
        return items
    return [
        items[round(index * (len(items) - 1) / (limit - 1))]
        for index in range(limit)
    ]


class OpenF1Client:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.openf1_base_url
        headers: dict[str, str] = {}
        if settings.openf1_api_key:
            headers["Authorization"] = f"Bearer {settings.openf1_api_key}"
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=settings.openf1_timeout,
            headers=headers,
        )
        self._request_spacing = (
            0.04 if settings.openf1_api_key else settings.openf1_request_spacing
        )
        self._request_lock = asyncio.Lock()
        self._last_request_at = 0.0
        self._blocked_until = 0.0
        self._response_cache: dict[
            tuple[str, tuple[tuple[str, str], ...]], tuple[float, list[dict]]
        ] = {}
        self._stale_endpoint_cache: dict[tuple[str, str], list[dict]] = {}
        self._session_meta_cache: dict[int, tuple[float, LiveSession | None]] = {}
        self._slow_bundle_cache: dict[int, tuple[float, tuple[list[dict], ...]]] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(
        self, endpoint: str, *, cache_ttl: float = 0.0, **params: Any
    ) -> list[dict]:
        clean = {k: v for k, v in params.items() if v is not None}
        request_key = (
            endpoint,
            tuple(sorted((str(key), str(value)) for key, value in clean.items())),
        )
        fallback_scope = str(clean.get("session_key", request_key[1]))
        fallback_key = (endpoint, fallback_scope)
        cached = self._response_cache.get(request_key)
        now = time.monotonic()
        if cached and cache_ttl > 0 and now - cached[0] < cache_ttl:
            return cached[1]

        # A single client-level gate smooths concurrent snapshot fan-out. The
        # cache is checked again inside the gate so duplicate StrictMode/API
        # requests coalesce instead of consuming upstream quota twice.
        async with self._request_lock:
            cached = self._response_cache.get(request_key)
            now = time.monotonic()
            if cached and cache_ttl > 0 and now - cached[0] < cache_ttl:
                return cached[1]
            wait_for = max(
                self._blocked_until - now,
                self._request_spacing - (now - self._last_request_at),
                0.0,
            )
            if wait_for:
                await asyncio.sleep(wait_for)
            try:
                resp = await self._client.get(f"/{endpoint}", params=clean)
                self._last_request_at = time.monotonic()
                if resp.status_code == 429:
                    retry_after = _to_float(resp.headers.get("Retry-After")) or 1.0
                    self._blocked_until = max(
                        self._blocked_until, self._last_request_at + retry_after
                    )
                resp.raise_for_status()
                data = resp.json()
                rows = data if isinstance(data, list) else []
                self._response_cache[request_key] = (time.monotonic(), rows)
                self._stale_endpoint_cache[fallback_key] = rows
                if len(self._response_cache) > 256:
                    oldest = min(
                        self._response_cache,
                        key=lambda key: self._response_cache[key][0],
                    )
                    self._response_cache.pop(oldest, None)
                return rows
            except httpx.HTTPError as exc:
                logger.warning("OpenF1 %s failed: %s", endpoint, exc)
                if cached:
                    return cached[1]
                return self._stale_endpoint_cache.get(fallback_key, [])

    # --- Navigation -------------------------------------------------------
    async def meetings(self, year: int) -> list[LiveMeeting]:
        rows = await self._get("meetings", year=year, cache_ttl=300.0)
        return [
            LiveMeeting(
                meeting_key=r["meeting_key"],
                meeting_name=r.get("meeting_name", ""),
                location=r.get("location"),
                country_name=r.get("country_name"),
                year=r.get("year"),
            )
            for r in rows
            if r.get("meeting_key") is not None
        ]

    async def sessions(
        self, *, year: int | None = None, meeting_key: int | None = None
    ) -> list[LiveSession]:
        rows = await self._get(
            "sessions", year=year, meeting_key=meeting_key, cache_ttl=30.0
        )
        return [
            LiveSession(
                session_key=r["session_key"],
                meeting_key=r.get("meeting_key", 0),
                session_name=r.get("session_name", ""),
                session_type=r.get("session_type"),
                date_start=r.get("date_start"),
                date_end=r.get("date_end"),
                location=r.get("location"),
                country_name=r.get("country_name"),
                year=r.get("year"),
            )
            for r in rows
            if r.get("session_key") is not None
        ]

    async def latest_session(self) -> LiveSession | None:
        rows = await self._get("sessions", session_key="latest", cache_ttl=4.0)
        if not rows:
            return None
        r = rows[-1]
        return LiveSession(
            session_key=r["session_key"],
            meeting_key=r.get("meeting_key", 0),
            session_name=r.get("session_name", ""),
            session_type=r.get("session_type"),
            date_start=r.get("date_start"),
            date_end=r.get("date_end"),
            location=r.get("location"),
            country_name=r.get("country_name"),
            year=r.get("year"),
        )

    async def session_by_key(self, session_key: int) -> LiveSession | None:
        cached = self._session_meta_cache.get(session_key)
        if cached and time.monotonic() - cached[0] < 600:
            return cached[1]
        rows = await self._get("sessions", session_key=session_key)
        if not rows:
            self._session_meta_cache[session_key] = (time.monotonic(), None)
            return None
        r = rows[-1]
        session = LiveSession(
            session_key=r["session_key"],
            meeting_key=r.get("meeting_key", 0),
            session_name=r.get("session_name", ""),
            session_type=r.get("session_type"),
            date_start=r.get("date_start"),
            date_end=r.get("date_end"),
            location=r.get("location"),
            country_name=r.get("country_name"),
            year=r.get("year"),
        )
        self._session_meta_cache[session_key] = (time.monotonic(), session)
        return session

    async def drivers(self, session_key: int) -> dict[int, dict]:
        rows = await self._get("drivers", session_key=session_key, cache_ttl=900.0)
        out: dict[int, dict] = {}
        for r in rows:
            num = r.get("driver_number")
            if num is not None:
                out[int(num)] = r
        return out

    # --- Live snapshot helpers -------------------------------------------
    @staticmethod
    def _latest_per_driver(rows: list[dict]) -> dict[int, dict]:
        """Keep the most recent row per driver_number (rows are time-ordered)."""
        out: dict[int, dict] = {}
        for r in rows:
            num = r.get("driver_number")
            if num is None:
                continue
            out[int(num)] = r  # later rows overwrite earlier ones
        return out

    @staticmethod
    def _parse_date(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None

    async def _slow_bundle(
        self, session_key: int
    ) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict]]:
        """Low-frequency streams shared across snapshot cycles.

        Laps, stints, pit events, race control and weather change far less often
        than car position. Caching them briefly avoids multiplying upstream load
        for each four-second snapshot.
        """
        cached = self._slow_bundle_cache.get(session_key)
        if cached and time.monotonic() - cached[0] < 12:
            return cached[1]  # type: ignore[return-value]
        bundle = await asyncio.gather(
            self._get("stints", session_key=session_key),
            self._get("laps", session_key=session_key),
            self._get("pit", session_key=session_key),
            self._get("race_control", session_key=session_key),
            self._get("weather", session_key=session_key),
        )
        typed = tuple(bundle)
        self._slow_bundle_cache[session_key] = (time.monotonic(), typed)
        return typed  # type: ignore[return-value]

    async def build_snapshot(
        self, session_key: int, drivers_meta: dict[int, dict] | None = None
    ) -> LiveSnapshot:
        session = await self.session_by_key(session_key)
        if drivers_meta is None:
            drivers_meta = await self.drivers(session_key)

        now = datetime.now(timezone.utc)
        start = self._parse_date(session.date_start if session else None)
        end = self._parse_date(session.date_end if session else None)
        is_upcoming = start is not None and now < start - timedelta(minutes=10)
        is_live = not is_upcoming and (
            end is None or now <= end + timedelta(hours=2)
        )
        since = _now_iso(-120)
        # Historical replay deliberately omits the enormous raw location/car
        # streams, while retaining the decision-critical timing history.
        fast_calls = []
        if not is_upcoming:
            fast_calls = [
                self._get(
                    "position",
                    session_key=session_key,
                    **({"date>": since} if is_live else {}),
                ),
                self._get(
                    "intervals",
                    session_key=session_key,
                    **({"date>": since} if is_live else {}),
                ),
            ]
        if is_live:
            fast_calls.extend(
                (
                    self._get(
                        "location",
                        session_key=session_key,
                        **{"date>": _now_iso(-20)},
                    ),
                    self._get(
                        "car_data",
                        session_key=session_key,
                        **{"date>": _now_iso(-20)},
                    ),
                )
            )
        if is_upcoming:
            fast_result: list[list[dict]] = []
            slow_result = ([], [], [], [], [])
        else:
            gathered_fast, slow_result = await asyncio.gather(
                asyncio.gather(*fast_calls),
                self._slow_bundle(session_key),
            )
            fast_result = list(gathered_fast)
        position_rows = fast_result[0] if fast_result else []
        interval_rows = fast_result[1] if len(fast_result) > 1 else []
        location_rows = fast_result[2] if len(fast_result) > 2 else []
        car_rows = fast_result[3] if len(fast_result) > 3 else []
        stint_rows, lap_rows, pit_rows, control_rows, weather_rows = slow_result

        positions = self._latest_per_driver(position_rows)
        intervals = self._latest_per_driver(interval_rows)
        locations = self._latest_per_driver(location_rows)
        cars = self._latest_per_driver(car_rows)
        latest_laps = self._latest_per_driver(lap_rows)

        first_positions: dict[int, int] = {}
        for row in position_rows:
            num = row.get("driver_number")
            pos = row.get("position")
            if num is not None and pos is not None and int(num) not in first_positions:
                first_positions[int(num)] = int(pos)

        pit_counts: dict[int, int] = {}
        for row in pit_rows:
            num = row.get("driver_number")
            if num is not None:
                pit_counts[int(num)] = pit_counts.get(int(num), 0) + 1

        # Current stint (highest lap_start) per driver.
        current_stint: dict[int, dict] = {}
        for r in stint_rows:
            num = r.get("driver_number")
            if num is None:
                continue
            num = int(num)
            prev = current_stint.get(num)
            if prev is None or (r.get("lap_start") or 0) >= (prev.get("lap_start") or 0):
                current_stint[num] = r

        states: list[LiveDriverState] = []
        all_nums = set(drivers_meta) | set(positions) | set(intervals)
        for num in all_nums:
            meta = drivers_meta.get(num, {})
            pos = positions.get(num, {})
            itv = intervals.get(num, {})
            loc = locations.get(num, {})
            car = cars.get(num, {})
            stint = current_stint.get(num, {})
            latest_lap = latest_laps.get(num, {})
            lap_number = latest_lap.get("lap_number")
            lap_start = stint.get("lap_start")
            tyre_age_start = stint.get("tyre_age_at_start") or 0
            tyre_age = None
            if lap_number is not None and lap_start is not None:
                tyre_age = max(
                    0, int(tyre_age_start) + int(lap_number) - int(lap_start) + 1
                )
            elif stint:
                tyre_age = int(tyre_age_start)
            current_position = pos.get("position")
            sampled_start = first_positions.get(num)
            position_change = (
                sampled_start - int(current_position)
                if sampled_start is not None and current_position is not None
                else None
            )
            color = meta.get("team_colour")
            states.append(
                LiveDriverState(
                    driver_number=num,
                    abbreviation=meta.get("name_acronym"),
                    full_name=meta.get("full_name"),
                    team_name=meta.get("team_name"),
                    team_color=f"#{color}" if color else None,
                    position=current_position,
                    gap_to_leader=itv.get("gap_to_leader"),
                    interval=itv.get("interval"),
                    last_lap_time=_to_float(latest_lap.get("lap_duration")),
                    current_lap=int(lap_number) if lap_number is not None else None,
                    compound=(stint.get("compound") or None),
                    tyre_age=tyre_age,
                    pit_stops=pit_counts.get(num, 0),
                    position_change=position_change,
                    is_pit_out_lap=bool(latest_lap.get("is_pit_out_lap")),
                    speed=car.get("speed"),
                    drs=car.get("drs"),
                    x=_to_float(loc.get("x")),
                    y=_to_float(loc.get("y")),
                )
            )
        states.sort(key=lambda s: (s.position is None, s.position or 999))

        weather = None
        if weather_rows:
            w = weather_rows[-1]
            weather = LiveWeather(
                air_temperature=_to_float(w.get("air_temperature")),
                track_temperature=_to_float(w.get("track_temperature")),
                humidity=_to_float(w.get("humidity")),
                rainfall=w.get("rainfall"),
                wind_speed=_to_float(w.get("wind_speed")),
            )

        race_control = None
        if control_rows:
            rc = control_rows[-1]
            race_control = RaceControlState(
                category=rc.get("category"),
                flag=rc.get("flag"),
                message=rc.get("message") or "Race-control update",
                lap_number=rc.get("lap_number"),
                timestamp=rc.get("date"),
            )

        phase = "upcoming" if is_upcoming else "live" if is_live else "replay"
        control_text = (
            f"{race_control.flag} {race_control.message}".upper()
            if race_control
            else ""
        )
        if "RED FLAG" in control_text:
            phase = "red-flag"
        elif "SAFETY CAR" in control_text:
            phase = "safety-car"
        elif "CHEQUERED" in control_text:
            phase = "finished"

        dated_rows = position_rows + interval_rows + lap_rows + control_rows
        source_timestamp = max(
            (str(row.get("date") or row.get("date_start") or "") for row in dated_rows),
            default="",
        ) or None
        current_lap = max(
            (state.current_lap or 0 for state in states), default=0
        ) or None
        generated_at = _now_iso()
        intelligence = build_live_intelligence(
            states,
            weather=weather,
            race_control=race_control,
            timestamp=source_timestamp or generated_at,
        )
        return LiveSnapshot(
            session_key=session_key,
            session_name=session.session_name if session else None,
            timestamp=generated_at,
            source_timestamp=source_timestamp,
            lap_number=current_lap,
            phase=phase,
            drivers=states,
            weather=weather,
            race_control=race_control,
            intelligence=intelligence,
        )

    async def gap_history(self, session_key: int) -> list[GapHistoryPoint]:
        rows = await self._get(
            "intervals", session_key=session_key, cache_ttl=30.0
        )
        grouped: dict[int, list[GapHistoryPoint]] = {}
        for r in rows:
            gap = r.get("gap_to_leader")
            driver_number = r.get("driver_number")
            if driver_number is None:
                continue
            point = (
                GapHistoryPoint(
                    timestamp=r.get("date", ""),
                    driver_number=int(driver_number),
                    # OpenF1 serializes numeric gaps as either JSON numbers or
                    # strings depending on the feed. `_to_float` handles both.
                    gap_to_leader=_to_float(gap),
                )
            )
            grouped.setdefault(point.driver_number, []).append(point)
        sampled = [
            point
            for points in grouped.values()
            for point in _sample_evenly(points, GAP_HISTORY_POINTS_PER_DRIVER)
        ]
        return sorted(sampled, key=lambda point: point.timestamp)


_client: OpenF1Client | None = None


def get_openf1_client() -> OpenF1Client:
    global _client
    if _client is None:
        _client = OpenF1Client()
    return _client
