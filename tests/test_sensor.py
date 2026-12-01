"""Tests for the sensors."""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gruenstromindex.const import ATTRIBUTION
from custom_components.gruenstromindex.sensor import GruenstromIndexSensor
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import NOW, TITLE, entity_id_for


async def test_gsi_sensor(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The main sensor shows the current hour and the upcoming forecast."""
    state = hass.states.get(entity_id_for(hass, "gsi"))

    assert state.state == "75.0"
    assert state.attributes["friendly_name"] == TITLE
    assert state.attributes["attribution"] == ATTRIBUTION
    assert state.attributes["forecast_fetched"] == NOW
    assert state.attributes["refresh_error"] is None
    forecast = state.attributes["forecast"]
    assert len(forecast) == 107
    assert forecast[0] == {
        "start": "2026-12-01T12:00:00+00:00",
        "end": "2026-12-01T13:00:00+00:00",
        "gsi": 75.0,
        "co2_g_standard": 107,
        "co2_g_oekostrom": 20,
    }
    assert forecast[-1]["start"] == "2026-12-05T22:00:00+00:00"
    assert forecast[-1]["gsi"] == 35.1


async def test_co2_sensor(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """CO2 of standard power for the current hour."""
    state = hass.states.get(entity_id_for(hass, "co2_g_standard"))

    assert state.state == "107"
    assert state.attributes["unit_of_measurement"] == "gCO2eq/kWh"
    assert "forecast" not in state.attributes


async def test_greenest_hour_sensor(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The greenest hour within the next 24 hours."""
    state = hass.states.get(entity_id_for(hass, "greenest_hour"))

    assert state.state == "2026-12-02T11:00:00+00:00"


async def test_green_power_co2_sensor_disabled_by_default(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The green-power-tariff CO2 sensor is created disabled."""
    entry = er.async_get(hass).async_get(entity_id_for(hass, "co2_g_oekostrom"))

    assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION


def test_forecast_attribute_is_not_recorded() -> None:
    """The forecast list is excluded from the recorder."""
    assert {
        "forecast",
        "forecast_fetched",
    } <= GruenstromIndexSensor._unrecorded_attributes
