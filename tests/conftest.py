"""Fixtures for the GrünstromIndex tests.

All API answers come from recorded responses in tests/fixtures. The tests never
reach the real API: requests go to Home Assistant's aiohttp mock, and the test
plugin blocks sockets. Refresh the recordings with scripts/record_fixtures.py.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
import json
from pathlib import Path
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.gruenstromindex.api import API_URL
from custom_components.gruenstromindex.const import CONF_ZIP_CODE, DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

FIXTURES = Path(__file__).parent / "fixtures"
ZIP_CODE = "67655"
TITLE = "GrünstromIndex 67655 Kaiserslautern"
# Inside the recorded forecast, which starts 2026-12-01 11:00 UTC.
NOW = datetime(2026, 12, 1, 12, 30, tzinfo=UTC)


def load_json(name: str) -> Any:
    """Load a recorded API response."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from custom_components."""


@pytest.fixture
def frozen_now(freezer) -> Generator[Any]:
    """Freeze time inside the recorded forecast."""
    freezer.move_to(NOW)
    return freezer


@pytest.fixture
def forecast_json() -> Any:
    """Recorded forecast for the test postcode."""
    return load_json("prediction_67655.json")


@pytest.fixture
def mock_api(
    aioclient_mock: AiohttpClientMocker, forecast_json: Any
) -> AiohttpClientMocker:
    """Answer forecast requests with the recorded response."""
    aioclient_mock.get(API_URL, params={"zip": ZIP_CODE}, json=forecast_json)
    return aioclient_mock


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A config entry for the test postcode."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=TITLE,
        unique_id=ZIP_CODE,
        data={CONF_ZIP_CODE: ZIP_CODE},
    )


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_api: AiohttpClientMocker,
    frozen_now: Any,
) -> MockConfigEntry:
    """Set up the integration with the recorded forecast."""
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    return mock_config_entry


def entity_id_for(hass: HomeAssistant, key: str) -> str:
    """Return the entity ID of a sensor by its description key.

    Works when exactly one GrünstromIndex entry is configured.
    """
    (entry,) = hass.config_entries.async_entries(DOMAIN)
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None
    return entity_id
