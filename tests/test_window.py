"""Tests for picking the greenest hours."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from custom_components.gruenstromindex.api import Forecast, parse_forecast
from custom_components.gruenstromindex.window import find_greenest_hours

from .conftest import NOW, ZIP_CODE

DAY = timedelta(hours=24)


@pytest.fixture
def forecast(forecast_json: Any) -> Forecast:
    """The recorded forecast."""
    return parse_forecast(ZIP_CODE, forecast_json)


def utc(day: int, hour: int) -> datetime:
    """A full hour in December 2026, UTC."""
    return datetime(2026, 12, day, hour, tzinfo=UTC)


@pytest.mark.parametrize(
    ("duration", "expected_starts", "now_in_window", "average"),
    [
        # The single greenest hour within 24 h is tomorrow 11:00 (86.5).
        (timedelta(hours=1), [utc(2, 11)], False, 86.5),
        # 90 minutes take the two 86.5 hours.
        (timedelta(minutes=90), [utc(2, 11), utc(2, 12)], False, 86.5),
        (timedelta(hours=3), [utc(2, 10), utc(2, 11), utc(2, 12)], False, 85.8),
        # After the four best hours, the next is a tie at 75.0 between now
        # (12:00) and tomorrow 08:00; the earlier hour wins. Only 30 minutes are
        # left of it, so 4.5 h do not cover 5 h and tomorrow 08:00 is added too.
        (
            timedelta(hours=5),
            [utc(1, 12), utc(2, 8), utc(2, 9), utc(2, 10), utc(2, 11), utc(2, 12)],
            True,
            81.5,
        ),
    ],
)
def test_greenest_hours(
    forecast: Forecast,
    duration: timedelta,
    expected_starts: list[datetime],
    now_in_window: bool,
    average: float,
) -> None:
    """The highest-index hours are picked and returned in time order."""
    result = find_greenest_hours(forecast.hours, NOW, duration, DAY)

    assert [hour.start for hour in result.hours] == expected_starts
    assert result.now_in_window is now_in_window
    assert result.start == expected_starts[0]
    assert result.average_gsi == average


def test_horizon_limits_candidates(forecast: Forecast) -> None:
    """With a 3 h horizon only the hours starting before 15:30 count."""
    result = find_greenest_hours(
        forecast.hours, NOW, timedelta(minutes=90), timedelta(hours=3)
    )

    assert [hour.start for hour in result.hours] == [utc(1, 12), utc(1, 13)]
    assert result.now_in_window is True


def test_current_hour_counts_with_remaining_time(forecast: Forecast) -> None:
    """Two minutes before the hour ends, the next hour is needed as well."""
    late = datetime(2026, 12, 1, 12, 58, tzinfo=UTC)

    result = find_greenest_hours(
        forecast.hours, late, timedelta(hours=1), timedelta(hours=1)
    )

    assert [hour.start for hour in result.hours] == [utc(1, 12), utc(1, 13)]
    assert result.now_in_window is True


def test_duration_longer_than_horizon_takes_all(forecast: Forecast) -> None:
    """If the load needs more hours than the horizon holds, all are used."""
    # 12:30 + 2 h = 14:30, so the hours starting at 12, 13 and 14 are candidates.
    result = find_greenest_hours(
        forecast.hours, NOW, timedelta(hours=10), timedelta(hours=2)
    )

    assert [hour.start for hour in result.hours] == [
        utc(1, 12),
        utc(1, 13),
        utc(1, 14),
    ]


def test_zero_duration(forecast: Forecast) -> None:
    """No duration selects nothing."""
    result = find_greenest_hours(forecast.hours, NOW, timedelta(), DAY)

    assert result.hours == ()
    assert result.now_in_window is False
    assert result.start is None
    assert result.average_gsi is None
    assert result.as_dict() == {
        "now_in_window": False,
        "start": None,
        "average_gsi": None,
        "hours": [],
    }


def test_now_after_forecast(forecast: Forecast) -> None:
    """A stale forecast yields no hours."""
    result = find_greenest_hours(forecast.hours, utc(10, 0), timedelta(hours=2), DAY)

    assert result.hours == ()
