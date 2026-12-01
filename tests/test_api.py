"""Tests for the API client and response parsing."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import aiohttp
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.gruenstromindex.api import (
    API_URL,
    GruenstromIndexAuthError,
    GruenstromIndexClient,
    GruenstromIndexConnectionError,
    GruenstromIndexNoDataError,
    parse_forecast,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .conftest import ZIP_CODE, load_json


def test_parse_recorded_forecast(forecast_json: Any) -> None:
    """The recorded response parses into sorted hourly entries."""
    forecast = parse_forecast(ZIP_CODE, forecast_json)

    assert forecast.zip_code == ZIP_CODE
    assert forecast.city == "Kaiserslautern"
    assert len(forecast.hours) == 108
    starts = [hour.start for hour in forecast.hours]
    assert starts == sorted(starts)

    first = forecast.hours[0]
    assert first.start == datetime(2026, 12, 1, 11, tzinfo=UTC)
    assert first.end == datetime(2026, 12, 1, 12, tzinfo=UTC)
    # The API sends 62.699999999999996; it is rounded to one decimal.
    assert first.gsi == 62.7
    assert first.co2_g_standard == 145
    assert first.co2_g_oekostrom == 27


def test_hour_at_and_upcoming(forecast_json: Any) -> None:
    """Hours are looked up by the moment they contain."""
    forecast = parse_forecast(ZIP_CODE, forecast_json)
    moment = datetime(2026, 12, 1, 12, 30, tzinfo=UTC)

    hour = forecast.hour_at(moment)
    assert hour is not None
    assert hour.start == datetime(2026, 12, 1, 12, tzinfo=UTC)
    assert hour.gsi == 75.0
    assert forecast.hour_at(datetime(2030, 1, 1, tzinfo=UTC)) is None
    assert len(forecast.upcoming(moment)) == 107


def test_parse_degraded_response() -> None:
    """A response without forecast hours raises NoDataError."""
    with pytest.raises(GruenstromIndexNoDataError, match="gsi_forecast_unavailable"):
        parse_forecast(ZIP_CODE, load_json("prediction_67655_degraded.json"))


@pytest.mark.parametrize("payload", [None, [], "text"])
def test_parse_unexpected_payload(payload: Any) -> None:
    """Anything but an object raises NoDataError."""
    with pytest.raises(GruenstromIndexNoDataError):
        parse_forecast(ZIP_CODE, payload)


def test_parse_skips_malformed_hours(forecast_json: Any) -> None:
    """Entries with missing or broken fields are skipped, not fatal."""
    hours = forecast_json["forecast"]
    del hours[0]["gsi"]
    hours[1]["timeframe"] = None
    hours[2]["co2_g_standard"] = "n/a"

    forecast = parse_forecast(ZIP_CODE, forecast_json)

    assert len(forecast.hours) == 106
    assert forecast.hours[0].co2_g_standard is None


async def test_client_fetches_forecast(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """Without a token, no Authorization header is sent."""
    client = GruenstromIndexClient(async_get_clientsession(hass), ZIP_CODE)

    forecast = await client.async_get_forecast()

    assert len(forecast.hours) == 108
    assert mock_api.call_count == 1
    _, url, _, headers = mock_api.mock_calls[0]
    assert url.query["zip"] == ZIP_CODE
    assert "Authorization" not in headers


async def test_client_sends_token(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """A token is sent as a bearer token."""
    client = GruenstromIndexClient(async_get_clientsession(hass), ZIP_CODE, "secret")

    await client.async_get_forecast()

    _, _, _, headers = mock_api.mock_calls[0]
    assert headers["Authorization"] == "Bearer secret"


@pytest.mark.parametrize(
    ("mock_kwargs", "error"),
    [
        ({"status": 500}, GruenstromIndexConnectionError),
        ({"status": 401}, GruenstromIndexAuthError),
        ({"status": 403}, GruenstromIndexAuthError),
        ({"exc": aiohttp.ClientError()}, GruenstromIndexConnectionError),
        ({"exc": TimeoutError()}, GruenstromIndexConnectionError),
        ({"text": "<html>not json</html>"}, GruenstromIndexConnectionError),
        (
            {"json": load_json("prediction_67655_degraded.json")},
            GruenstromIndexNoDataError,
        ),
    ],
)
async def test_client_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_kwargs: dict[str, Any],
    error: type[Exception],
) -> None:
    """HTTP errors, network errors and empty answers map to client errors."""
    aioclient_mock.get(API_URL, params={"zip": ZIP_CODE}, **mock_kwargs)
    client = GruenstromIndexClient(async_get_clientsession(hass), ZIP_CODE)

    with pytest.raises(error):
        await client.async_get_forecast()
