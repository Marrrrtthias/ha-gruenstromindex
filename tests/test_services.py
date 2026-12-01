"""Tests for the get_best_hours action."""

from __future__ import annotations

from typing import Any

import probatio
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.gruenstromindex.const import DOMAIN
from custom_components.gruenstromindex.services import SERVICE_GET_BEST_HOURS
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .conftest import ZIP_CODE


async def _call(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    return await hass.services.async_call(
        DOMAIN, SERVICE_GET_BEST_HOURS, data, blocking=True, return_response=True
    )


async def test_get_best_hours(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: AiohttpClientMocker,
) -> None:
    """The greenest hours within 24 hours come from the cached forecast."""
    calls = mock_api.call_count

    response = await _call(
        hass,
        {"config_entry": init_integration.entry_id, "duration": {"minutes": 90}},
    )

    assert response == {
        "zip_code": ZIP_CODE,
        "now_in_window": False,
        "start": "2026-12-02T11:00:00+00:00",
        "average_gsi": 86.5,
        "hours": [
            {
                "start": "2026-12-02T11:00:00+00:00",
                "end": "2026-12-02T12:00:00+00:00",
                "gsi": 86.5,
                "co2_g_standard": 72,
                "co2_g_oekostrom": 13,
            },
            {
                "start": "2026-12-02T12:00:00+00:00",
                "end": "2026-12-02T13:00:00+00:00",
                "gsi": 86.5,
                "co2_g_standard": 72,
                "co2_g_oekostrom": 13,
            },
        ],
    }
    assert mock_api.call_count == calls


async def test_get_best_hours_with_horizon(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """A short horizon keeps the choice to the next hours.

    The entry can be left out when only one is configured.
    """
    response = await _call(hass, {"duration": "01:30:00", "horizon": {"hours": 3}})

    assert response["now_in_window"] is True
    assert [hour["start"] for hour in response["hours"]] == [
        "2026-12-01T12:00:00+00:00",
        "2026-12-01T13:00:00+00:00",
    ]


async def test_get_best_hours_requires_duration(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The duration is required."""
    with pytest.raises(probatio.Invalid) as err:
        await _call(hass, {})
    assert err.value.path == ["duration"]


@pytest.mark.parametrize("horizon", [{"hours": 97}, {"minutes": 30}])
async def test_get_best_hours_rejects_horizon(
    hass: HomeAssistant, init_integration: MockConfigEntry, horizon: dict
) -> None:
    """The horizon must lie between one and 96 hours."""
    with pytest.raises(probatio.Invalid) as err:
        await _call(hass, {"duration": {"hours": 1}, "horizon": horizon})
    assert err.value.path == ["horizon"]


async def test_get_best_hours_entry_not_loaded(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """An unloaded entry cannot answer."""
    await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError):
        await _call(
            hass,
            {"config_entry": init_integration.entry_id, "duration": {"hours": 1}},
        )
