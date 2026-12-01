"""Tests for setup, unload and the update coordinator."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.gruenstromindex.api import API_URL
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

from .conftest import NOW, ZIP_CODE, entity_id_for


async def test_setup_and_unload(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The entry loads and unloads."""
    assert init_integration.state is ConfigEntryState.LOADED

    assert await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()

    assert init_integration.state is ConfigEntryState.NOT_LOADED


async def test_setup_retry_when_api_fails(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    frozen_now: Any,
) -> None:
    """Without a first forecast, setup is retried later."""
    aioclient_mock.get(API_URL, params={"zip": ZIP_CODE}, status=500)
    mock_config_entry.add_to_hass(hass)

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_states_follow_the_clock(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: AiohttpClientMocker,
    frozen_now: Any,
) -> None:
    """At a new hour the state moves on without another API request."""
    entity_id = entity_id_for(hass, "gsi")
    assert hass.states.get(entity_id).state == "75.0"
    calls = mock_api.call_count

    # 12:30 -> 13:00:01 UTC, before the hourly refresh is due.
    frozen_now.tick(timedelta(minutes=30, seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get(entity_id).state == "74.1"
    assert mock_api.call_count == calls


async def test_failed_refresh_keeps_forecast(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    frozen_now: Any,
) -> None:
    """A failed refresh keeps the old forecast while it covers the present."""
    entity_id = entity_id_for(hass, "gsi")
    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, params={"zip": ZIP_CODE}, status=500)

    frozen_now.tick(timedelta(hours=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert aioclient_mock.call_count == 1
    state = hass.states.get(entity_id)
    assert state.state == "74.1"
    # The failure stays visible although the old forecast is still used.
    assert state.attributes["refresh_error"] == ("HTTP 500 from GrünstromIndex API")
    assert state.attributes["forecast_fetched"] == NOW


async def test_failed_refresh_with_stale_forecast(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    frozen_now: Any,
) -> None:
    """Once the forecast has run out, the sensors become unavailable."""
    entity_id = entity_id_for(hass, "gsi")
    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, params={"zip": ZIP_CODE}, status=500)

    # The recorded forecast ends 2026-12-05 23:00 UTC.
    frozen_now.move_to("2026-12-06 01:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


async def test_forecast_running_out_makes_sensors_unavailable(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: AiohttpClientMocker,
    frozen_now: Any,
) -> None:
    """A forecast that no longer covers the present is not shown as unknown.

    The API keeps answering, but with the same recorded forecast, which ends
    2026-12-05 23:00 UTC.
    """
    frozen_now.move_to("2026-12-06 01:00:00+00:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    for key in ("gsi", "co2_g_standard", "greenest_hour"):
        assert hass.states.get(entity_id_for(hass, key)).state == STATE_UNAVAILABLE
