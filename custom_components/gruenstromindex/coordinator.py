"""Data update coordinator for the GrünstromIndex integration."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, override

from homeassistant.const import CONF_API_TOKEN
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import Forecast, GruenstromIndexClient, GruenstromIndexError
from .const import CONF_ZIP_CODE, DOMAIN, LOGGER, UPDATE_INTERVAL

if TYPE_CHECKING:
    from . import GruenstromIndexConfigEntry


class GruenstromIndexCoordinator(DataUpdateCoordinator[Forecast]):
    """Fetch the forecast hourly and refresh entities at every full hour."""

    config_entry: GruenstromIndexConfigEntry

    def __init__(
        self, hass: HomeAssistant, config_entry: GruenstromIndexConfigEntry
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = GruenstromIndexClient(
            async_get_clientsession(hass),
            config_entry.data[CONF_ZIP_CODE],
            config_entry.data.get(CONF_API_TOKEN),
        )
        self._unsub_hourly: CALLBACK_TYPE | None = None
        self.last_fetched: datetime | None = None
        """When the forecast in `data` was fetched."""
        self.last_error: str | None = None
        """Error of the latest refresh, None if it succeeded."""

    @override
    async def _async_setup(self) -> None:
        """Refresh entity states when a new hour starts."""
        self._unsub_hourly = async_track_time_change(
            self.hass, self._async_new_hour, minute=0, second=1
        )

    @callback
    def _async_new_hour(self, _now: datetime) -> None:
        if self.data is not None:
            self.async_update_listeners()

    @override
    async def async_shutdown(self) -> None:
        """Stop the hourly refresh."""
        if self._unsub_hourly:
            self._unsub_hourly()
            self._unsub_hourly = None
        await super().async_shutdown()

    @override
    async def _async_update_data(self) -> Forecast:
        try:
            forecast = await self.client.async_get_forecast()
        except GruenstromIndexError as err:
            self.last_error = str(err)
            # A forecast reaches days ahead, so a failed refresh is no reason
            # to drop data that still covers the current hour. The failure
            # stays visible in last_error, in diagnostics and as an attribute.
            if self.data is not None and self.data.hour_at(dt_util.utcnow()):
                LOGGER.warning(
                    "Could not refresh the GrünstromIndex forecast, keeping the "
                    "previous one: %s",
                    err,
                )
                return self.data
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        self.last_fetched = dt_util.utcnow()
        self.last_error = None
        return forecast
