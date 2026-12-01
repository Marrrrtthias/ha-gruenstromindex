"""Tests for diagnostics."""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gruenstromindex.const import CONF_ZIP_CODE, DOMAIN
from custom_components.gruenstromindex.diagnostics import (
    async_get_config_entry_diagnostics,
)
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant

from .conftest import TITLE, ZIP_CODE


async def test_diagnostics_redact_token(
    hass: HomeAssistant, mock_api, frozen_now
) -> None:
    """The token never appears in diagnostics."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=TITLE,
        unique_id=ZIP_CODE,
        data={CONF_ZIP_CODE: ZIP_CODE, CONF_API_TOKEN: "secret"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["entry_data"] == {
        CONF_ZIP_CODE: ZIP_CODE,
        CONF_API_TOKEN: "**REDACTED**",
    }
    assert diagnostics["city"] == "Kaiserslautern"
    assert len(diagnostics["hours"]) == 108
    assert "secret" not in str(diagnostics)
