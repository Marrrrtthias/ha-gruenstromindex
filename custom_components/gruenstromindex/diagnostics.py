"""Diagnostics for the GrünstromIndex integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant

if TYPE_CHECKING:
    from . import GruenstromIndexConfigEntry

TO_REDACT = {CONF_API_TOKEN}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: GruenstromIndexConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    forecast = coordinator.data
    return {
        "entry_data": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "last_fetched": coordinator.last_fetched,
        "last_error": coordinator.last_error,
        "city": forecast.city,
        "hours": [hour.as_dict() for hour in forecast.hours],
    }
