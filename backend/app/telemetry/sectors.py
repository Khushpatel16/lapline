"""Pure sector-leaderboard logic (no FastF1 dependency — easy to unit test)."""
from __future__ import annotations

from ..models.common import SectorLeaderboardRow, SessionSectorResponse


def _min_positive(values: list[float | None]) -> float | None:
    nums = [v for v in values if v is not None and v > 0]
    return min(nums) if nums else None


def build_sector_leaderboard(
    *,
    year: int,
    event_name: str,
    session_name: str,
    session_code: str,
    entries: list[dict],
) -> SessionSectorResponse:
    """Build a sector timing board from per-driver best sector times.

    Each entry dict must include: driver, full_name, team_name, team_color,
    best_s1, best_s2, best_s3 (floats in seconds or None).
    """
    purple_s1 = _min_positive([e.get("best_s1") for e in entries])
    purple_s2 = _min_positive([e.get("best_s2") for e in entries])
    purple_s3 = _min_positive([e.get("best_s3") for e in entries])

    session_theoretical: float | None = None
    if purple_s1 is not None and purple_s2 is not None and purple_s3 is not None:
        session_theoretical = purple_s1 + purple_s2 + purple_s3

    rows: list[SectorLeaderboardRow] = []
    for e in entries:
        s1, s2, s3 = e.get("best_s1"), e.get("best_s2"), e.get("best_s3")
        theoretical: float | None = None
        if s1 is not None and s2 is not None and s3 is not None:
            theoretical = s1 + s2 + s3
        gap: float | None = None
        if theoretical is not None and session_theoretical is not None:
            gap = theoretical - session_theoretical
        rows.append(
            SectorLeaderboardRow(
                driver=e["driver"],
                full_name=e.get("full_name"),
                team_name=e.get("team_name"),
                team_color=e.get("team_color"),
                best_s1=s1,
                best_s2=s2,
                best_s3=s3,
                theoretical_best=theoretical,
                gap_to_session_best=gap,
                purple_s1=s1 is not None and s1 == purple_s1,
                purple_s2=s2 is not None and s2 == purple_s2,
                purple_s3=s3 is not None and s3 == purple_s3,
            )
        )

    rows.sort(
        key=lambda r: (
            r.theoretical_best is None,
            r.theoretical_best if r.theoretical_best is not None else float("inf"),
            r.driver,
        )
    )

    return SessionSectorResponse(
        year=year,
        event_name=event_name,
        session_name=session_name,
        session_code=session_code,
        purple_s1=purple_s1,
        purple_s2=purple_s2,
        purple_s3=purple_s3,
        session_theoretical_best=session_theoretical,
        rows=rows,
    )
