"""Pure validation helpers shared by the strategy API and unit tests."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyLapError:
    name: str
    covered: int
    expected: int

    @property
    def message(self) -> str:
        return (
            f"Strategy '{self.name}' covers {self.covered} laps "
            f"but the race is {self.expected} laps."
        )


def validate_strategy_lap_totals(
    plans: list[tuple[str, int]],
    total_laps: int | None,
) -> list[StrategyLapError]:
    """Return errors for any strategy whose stint laps do not match race length.

    ``plans`` is a list of ``(name, covered_laps)``.
    """
    if not total_laps:
        return []
    errors: list[StrategyLapError] = []
    for name, covered in plans:
        if covered != total_laps:
            errors.append(StrategyLapError(name=name, covered=covered, expected=total_laps))
    return errors
