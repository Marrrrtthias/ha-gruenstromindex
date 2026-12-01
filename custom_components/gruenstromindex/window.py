"""Find the greenest hours of a forecast for a given charging duration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import math
from typing import Any

from .api import ForecastHour


@dataclass(frozen=True, slots=True)
class GreenestHours:
    """The greenest hours within a horizon, sorted by start time."""

    hours: tuple[ForecastHour, ...]
    now_in_window: bool
    """True if the hour containing `now` is one of the greenest hours."""

    @property
    def start(self) -> datetime | None:
        """Start of the first selected hour."""
        return self.hours[0].start if self.hours else None

    @property
    def average_gsi(self) -> float | None:
        """Average GrünstromIndex of the selected hours."""
        if not self.hours:
            return None
        return round(sum(hour.gsi for hour in self.hours) / len(self.hours), 1)

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "now_in_window": self.now_in_window,
            "start": self.start.isoformat() if self.start else None,
            "average_gsi": self.average_gsi,
            "hours": [hour.as_dict() for hour in self.hours],
        }


def find_greenest_hours(
    hours: tuple[ForecastHour, ...],
    now: datetime,
    duration: timedelta,
    horizon: timedelta,
) -> GreenestHours:
    """Pick the hours with the highest GrünstromIndex.

    Candidates are the hour containing `now` and every hour that starts before
    `now + horizon`. The duration is rounded up to whole hours. The selected
    hours need not be consecutive: charging may pause between them. The current
    hour counts as a full hour even when part of it has already passed.
    """
    needed = math.ceil(duration / timedelta(hours=1)) if duration > timedelta() else 0
    end_of_horizon = now + horizon
    candidates = [
        hour for hour in hours if hour.end > now and hour.start < end_of_horizon
    ]
    # Highest index first; on a tie the earlier hour wins.
    ranked = sorted(candidates, key=lambda hour: (-hour.gsi, hour.start))
    selected = tuple(sorted(ranked[:needed], key=lambda hour: hour.start))
    return GreenestHours(
        hours=selected,
        now_in_window=any(hour.contains(now) for hour in selected),
    )
