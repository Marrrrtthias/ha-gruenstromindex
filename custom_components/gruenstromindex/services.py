"""Actions of the GrünstromIndex integration."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import probatio

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.helpers import config_validation as cv, service
from homeassistant.util import dt as dt_util

from .const import DEFAULT_HORIZON, DOMAIN
from .window import find_greenest_hours

if TYPE_CHECKING:
    from . import GruenstromIndexConfigEntry

SERVICE_GET_FORECAST = "get_forecast"
ATTR_CONFIG_ENTRY = "config_entry"
ATTR_DURATION = "duration"
ATTR_HORIZON = "horizon"

MAX_HORIZON = timedelta(hours=96)

GET_FORECAST_SCHEMA = probatio.Schema(
    {
        probatio.Optional(ATTR_CONFIG_ENTRY): cv.string,
        probatio.Optional(ATTR_DURATION): probatio.All(
            cv.time_period, cv.positive_timedelta
        ),
        probatio.Optional(ATTR_HORIZON, default=DEFAULT_HORIZON): probatio.All(
            cv.time_period,
            cv.positive_timedelta,
            probatio.Range(min=timedelta(hours=1), max=MAX_HORIZON),
        ),
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""

    async def get_forecast(call: ServiceCall) -> ServiceResponse:
        # Without a config entry, the only loaded one is used.
        entry: GruenstromIndexConfigEntry = service.async_get_config_entry(
            hass, DOMAIN, call.data.get(ATTR_CONFIG_ENTRY)
        )

        # Answer from the cached forecast; the API is polled by the coordinator
        # only, so frequent calls from automations cost no requests.
        forecast = entry.runtime_data.data
        now = dt_util.utcnow()
        horizon: timedelta = call.data[ATTR_HORIZON]
        upcoming = [
            hour for hour in forecast.upcoming(now) if hour.start < now + horizon
        ]

        response: dict = {
            "zip_code": forecast.zip_code,
            "forecast": [hour.as_dict() for hour in upcoming],
        }
        if ATTR_DURATION in call.data:
            response["greenest_hours"] = find_greenest_hours(
                forecast.hours, now, call.data[ATTR_DURATION], horizon
            ).as_dict()
        return response

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_FORECAST,
        get_forecast,
        schema=GET_FORECAST_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
