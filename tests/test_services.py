"""Tests for the get_forecast action."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.gruenstromindex.const import DOMAIN
from custom_components.gruenstromindex.services import SERVICE_GET_FORECAST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .conftest import ZIP_CODE


async def _call(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    return await hass.services.async_call(
        DOMAIN, SERVICE_GET_FORECAST, data, blocking=True, return_response=True
    )


async def test_get_forecast(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Without a duration, only the forecast for the next 24 hours is returned."""
    response = await _call(hass, {"config_entry": init_integration.entry_id})

    assert response["zip_code"] == ZIP_CODE
    assert "greenest_hours" not in response
    # The current hour plus every hour starting before 12:30 tomorrow.
    assert len(response["forecast"]) == 25
    assert response["forecast"][0] == {
        "start": "2026-12-01T12:00:00+00:00",
        "end": "2026-12-01T13:00:00+00:00",
        "gsi": 75.0,
        "co2_g_standard": 107,
        "co2_g_oekostrom": 20,
    }


async def test_get_forecast_with_duration(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: AiohttpClientMocker,
) -> None:
    """With a duration, the greenest hours come from the cached forecast."""
    calls = mock_api.call_count

    # The entry can be left out when only one is configured.
    response = await _call(hass, {"duration": {"minutes": 90}})

    greenest = response["greenest_hours"]
    assert greenest["now_in_window"] is False
    assert greenest["start"] == "2026-12-02T11:00:00+00:00"
    assert greenest["average_gsi"] == 86.5
    assert [hour["start"] for hour in greenest["hours"]] == [
        "2026-12-02T11:00:00+00:00",
        "2026-12-02T12:00:00+00:00",
    ]
    assert mock_api.call_count == calls


async def test_get_forecast_with_horizon(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """A short horizon limits forecast and greenest hours alike."""
    response = await _call(hass, {"duration": "02:00:00", "horizon": {"hours": 3}})

    assert len(response["forecast"]) == 4
    assert response["greenest_hours"]["now_in_window"] is True
    assert [hour["start"] for hour in response["greenest_hours"]["hours"]] == [
        "2026-12-01T12:00:00+00:00",
        "2026-12-01T13:00:00+00:00",
    ]


@pytest.mark.parametrize("horizon", [{"hours": 97}, {"minutes": 30}])
async def test_get_forecast_rejects_horizon(
    hass: HomeAssistant, init_integration: MockConfigEntry, horizon: dict
) -> None:
    """The horizon must lie between one and 96 hours."""
    with pytest.raises(Exception, match="horizon"):
        await _call(hass, {"horizon": horizon})


async def test_get_forecast_entry_not_loaded(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """An unloaded entry cannot answer."""
    await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError):
        await _call(hass, {"config_entry": init_integration.entry_id})
