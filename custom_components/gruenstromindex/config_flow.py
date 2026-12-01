"""Config flow for the GrünstromIndex integration."""

from __future__ import annotations

from typing import Any, override

import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    Forecast,
    GruenstromIndexAuthError,
    GruenstromIndexClient,
    GruenstromIndexConnectionError,
    GruenstromIndexNoDataError,
)
from .const import CONF_ZIP_CODE, DOMAIN, LOGGER

TOKEN_URL = "https://console.corrently.io/"


def _schema(defaults: dict[str, Any]) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(
                CONF_ZIP_CODE, default=defaults.get(CONF_ZIP_CODE, "")
            ): TextSelector(),
            probatio.Optional(
                CONF_API_TOKEN,
                description={"suggested_value": defaults.get(CONF_API_TOKEN)},
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        }
    )


def _title(forecast: Forecast) -> str:
    title = f"GrünstromIndex {forecast.zip_code}"
    return f"{title} {forecast.city}" if forecast.city else title


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    data = {CONF_ZIP_CODE: user_input[CONF_ZIP_CODE].strip()}
    if token := (user_input.get(CONF_API_TOKEN) or "").strip():
        data[CONF_API_TOKEN] = token
    return data


class GruenstromIndexConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a GrünstromIndex postcode."""

    VERSION = 1

    async def _async_validate(
        self, data: dict[str, Any]
    ) -> tuple[Forecast | None, dict[str, str]]:
        zip_code = data[CONF_ZIP_CODE]
        if not (len(zip_code) == 5 and zip_code.isdigit()):
            return None, {CONF_ZIP_CODE: "invalid_zip_code"}

        client = GruenstromIndexClient(
            async_get_clientsession(self.hass), zip_code, data.get(CONF_API_TOKEN)
        )
        try:
            return await client.async_get_forecast(), {}
        except GruenstromIndexNoDataError:
            return None, {CONF_ZIP_CODE: "no_data"}
        except GruenstromIndexAuthError:
            return None, {CONF_API_TOKEN: "invalid_auth"}
        except GruenstromIndexConnectionError:
            return None, {"base": "cannot_connect"}
        except Exception:
            LOGGER.exception("Unexpected error while validating the postcode")
            return None, {"base": "unknown"}

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for postcode and optional token."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            await self.async_set_unique_id(data[CONF_ZIP_CODE])
            self._abort_if_unique_id_configured()
            forecast, errors = await self._async_validate(data)
            if forecast is not None:
                return self.async_create_entry(title=_title(forecast), data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}),
            errors=errors,
            description_placeholders={"token_url": TOKEN_URL},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change postcode or token."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            await self.async_set_unique_id(data[CONF_ZIP_CODE])
            if data[CONF_ZIP_CODE] != entry.unique_id:
                self._abort_if_unique_id_configured()
            forecast, errors = await self._async_validate(data)
            if forecast is not None:
                # Entity unique IDs use the entry ID, so the entities keep
                # their IDs and history when the postcode changes.
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=data[CONF_ZIP_CODE],
                    title=_title(forecast),
                    data=data,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_schema(user_input or dict(entry.data)),
            errors=errors,
            description_placeholders={"token_url": TOKEN_URL},
        )
