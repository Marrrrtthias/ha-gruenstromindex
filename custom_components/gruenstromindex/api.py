"""Client for the STROMDAO GrünstromIndex forecast API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import aiohttp

API_URL = "https://api.corrently.io/v2.0/gsi/prediction"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


class GruenstromIndexError(Exception):
    """Base error for the GrünstromIndex API."""


class GruenstromIndexConnectionError(GruenstromIndexError):
    """The API could not be reached or answered with an HTTP error."""


class GruenstromIndexAuthError(GruenstromIndexError):
    """The API rejected the token."""


class GruenstromIndexNoDataError(GruenstromIndexError):
    """The API answered, but has no forecast for the postcode."""


@dataclass(frozen=True, slots=True)
class ForecastHour:
    """One hour of the GrünstromIndex forecast."""

    start: datetime
    end: datetime
    gsi: float
    """GrünstromIndex, 0 (little green power) to 100 (much green power)."""
    co2_g_standard: int | None
    """CO2 emissions of standard grid power in g/kWh."""
    co2_g_oekostrom: int | None
    """CO2 emissions of green power tariffs in g/kWh."""

    def contains(self, moment: datetime) -> bool:
        """Return True if the moment falls into this hour."""
        return self.start <= moment < self.end

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "gsi": self.gsi,
            "co2_g_standard": self.co2_g_standard,
            "co2_g_oekostrom": self.co2_g_oekostrom,
        }


@dataclass(frozen=True, slots=True)
class Forecast:
    """The forecast for one postcode, sorted by start time."""

    zip_code: str
    city: str | None
    hours: tuple[ForecastHour, ...]

    def hour_at(self, moment: datetime) -> ForecastHour | None:
        """Return the forecast hour that contains the moment."""
        return next((hour for hour in self.hours if hour.contains(moment)), None)

    def upcoming(self, now: datetime) -> tuple[ForecastHour, ...]:
        """Return the current and all future hours."""
        return tuple(hour for hour in self.hours if hour.end > now)


def _timestamp(milliseconds: Any) -> datetime:
    return datetime.fromtimestamp(int(milliseconds) / 1000, tz=UTC)


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return round(float(value))
    except TypeError, ValueError:
        return None


def parse_forecast(zip_code: str, payload: Any) -> Forecast:
    """Parse an API response into a Forecast.

    Raises GruenstromIndexNoDataError when the response holds no usable hours,
    which is how the API answers an unknown postcode.
    """
    if not isinstance(payload, dict):
        raise GruenstromIndexNoDataError("Unexpected response format")

    hours: dict[datetime, ForecastHour] = {}
    for item in payload.get("forecast") or []:
        try:
            timeframe = item["timeframe"]
            hour = ForecastHour(
                start=_timestamp(timeframe["start"]),
                end=_timestamp(timeframe["end"]),
                gsi=round(float(item["gsi"]), 1),
                co2_g_standard=_optional_int(item.get("co2_g_standard")),
                co2_g_oekostrom=_optional_int(item.get("co2_g_oekostrom")),
            )
        except KeyError, TypeError, ValueError:
            continue
        if hour.end > hour.start:
            hours[hour.start] = hour

    if not hours:
        reason = payload.get("reason") or "empty forecast"
        raise GruenstromIndexNoDataError(f"No forecast for {zip_code}: {reason}")

    location = payload.get("location") or {}
    return Forecast(
        zip_code=zip_code,
        city=location.get("city") if isinstance(location, dict) else None,
        hours=tuple(hours[start] for start in sorted(hours)),
    )


class GruenstromIndexClient:
    """Fetch the GrünstromIndex forecast for one German postcode."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        zip_code: str,
        token: str | None = None,
    ) -> None:
        """Initialize the client."""
        self._session = session
        self.zip_code = zip_code
        self._token = token

    async def async_get_forecast(self) -> Forecast:
        """Fetch and parse the forecast."""
        headers = {"Accept": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        try:
            async with self._session.get(
                API_URL,
                params={"zip": self.zip_code},
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            ) as response:
                if response.status in (401, 403):
                    raise GruenstromIndexAuthError(
                        f"Token rejected (HTTP {response.status})"
                    )
                if response.status >= 400:
                    raise GruenstromIndexConnectionError(
                        f"HTTP {response.status} from GrünstromIndex API"
                    )
                payload = await response.json(content_type=None)
        except TimeoutError as err:
            raise GruenstromIndexConnectionError("Request timed out") from err
        except aiohttp.ClientError as err:
            raise GruenstromIndexConnectionError(str(err)) from err
        except ValueError as err:
            raise GruenstromIndexConnectionError("Response is not JSON") from err

        return parse_forecast(self.zip_code, payload)
