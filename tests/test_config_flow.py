"""Tests for the config flow."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.gruenstromindex.api import API_URL
from custom_components.gruenstromindex.config_flow import TOKEN_URL
from custom_components.gruenstromindex.const import CONF_ZIP_CODE, DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import TITLE, ZIP_CODE, entity_id_for, load_json


@pytest.fixture(autouse=True)
def no_setup(request: pytest.FixtureRequest) -> Any:
    """Do not set up the entry once it is created, unless marked real_setup."""
    if request.node.get_closest_marker("real_setup"):
        yield None
        return
    with patch(
        "custom_components.gruenstromindex.async_setup_entry", return_value=True
    ) as mock_setup:
        yield mock_setup


async def test_user_flow(hass: HomeAssistant, mock_api: AiohttpClientMocker) -> None:
    """A valid postcode creates an entry named after the city."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}
    assert result["description_placeholders"] == {"token_url": TOKEN_URL}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: f" {ZIP_CODE} "}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == TITLE
    assert result["data"] == {CONF_ZIP_CODE: ZIP_CODE}
    assert result["result"].unique_id == ZIP_CODE


async def test_user_flow_with_token(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """A token is stored and used for the validation request."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE, CONF_API_TOKEN: "secret"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_ZIP_CODE: ZIP_CODE, CONF_API_TOKEN: "secret"}
    assert mock_api.mock_calls[0][3]["Authorization"] == "Bearer secret"


@pytest.mark.parametrize(
    ("mock_kwargs", "errors"),
    [
        (
            {"json": load_json("prediction_67655_degraded.json")},
            {CONF_ZIP_CODE: "no_data"},
        ),
        ({"status": 500}, {"base": "cannot_connect"}),
        ({"status": 401}, {CONF_API_TOKEN: "invalid_auth"}),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    forecast_json: Any,
    mock_kwargs: dict[str, Any],
    errors: dict[str, str],
) -> None:
    """API problems show an error and the flow recovers once they are gone."""
    aioclient_mock.get(API_URL, params={"zip": ZIP_CODE}, **mock_kwargs)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors

    aioclient_mock.clear_requests()
    aioclient_mock.get(API_URL, params={"zip": ZIP_CODE}, json=forecast_json)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("zip_code", ["6765", "676555", "6765a"])
async def test_user_flow_invalid_zip_code(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, zip_code: str
) -> None:
    """Malformed postcodes are rejected without asking the API."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: zip_code}
    )

    assert result["errors"] == {CONF_ZIP_CODE: "invalid_zip_code"}
    assert aioclient_mock.call_count == 0


async def test_user_flow_unknown_error(hass: HomeAssistant) -> None:
    """An unexpected exception shows the generic error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    with patch(
        "custom_components.gruenstromindex.config_flow.GruenstromIndexClient.async_get_forecast",
        side_effect=RuntimeError,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE}
        )

    assert result["errors"] == {"base": "unknown"}


async def test_user_flow_already_configured(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The same postcode cannot be added twice."""
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert aioclient_mock.call_count == 0


async def test_reconfigure_adds_token(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_api: AiohttpClientMocker,
) -> None:
    """Reconfiguring the same postcode stores a new token."""
    mock_config_entry.add_to_hass(hass)
    result = await mock_config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"] == {"token_url": TOKEN_URL}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE, CONF_API_TOKEN: "secret"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.data == {CONF_ZIP_CODE: ZIP_CODE, CONF_API_TOKEN: "secret"}


async def test_reconfigure_removes_token(
    hass: HomeAssistant, mock_api: AiohttpClientMocker
) -> None:
    """Clearing the token field removes the stored token."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=ZIP_CODE,
        data={CONF_ZIP_CODE: ZIP_CODE, CONF_API_TOKEN: "secret"},
    )
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE, CONF_API_TOKEN: ""}
    )

    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_ZIP_CODE: ZIP_CODE}


async def test_reconfigure_to_configured_zip_code(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Switching to a postcode another entry already uses is refused."""
    mock_config_entry.add_to_hass(hass)
    other = MockConfigEntry(
        domain=DOMAIN, unique_id="71254", data={CONF_ZIP_CODE: "71254"}
    )
    other.add_to_hass(hass)
    result = await other.start_reconfigure_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: ZIP_CODE}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert other.data == {CONF_ZIP_CODE: "71254"}
    assert aioclient_mock.call_count == 0


@pytest.mark.real_setup
async def test_reconfigure_to_other_zip_code(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_api: AiohttpClientMocker,
    frozen_now: Any,
) -> None:
    """A new postcode renames the entry; the entities keep their IDs."""
    mock_api.get(
        API_URL, params={"zip": "71254"}, json=load_json("prediction_71254.json")
    )
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    entity_id = entity_id_for(hass, "gsi")

    result = await mock_config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_ZIP_CODE: "71254"}
    )
    await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert mock_config_entry.unique_id == "71254"
    assert mock_config_entry.title == "GrünstromIndex 71254 Ditzingen"
    assert mock_config_entry.data == {CONF_ZIP_CODE: "71254"}
    assert entity_id_for(hass, "gsi") == entity_id
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, mock_config_entry.entry_id), mock_config_entry.entry_id
    )
    assert device.name == "GrünstromIndex 71254 Ditzingen"
    assert (
        len(
            er.async_entries_for_config_entry(
                er.async_get(hass), mock_config_entry.entry_id
            )
        )
        == 4
    )
