"""Sensors for the GrünstromIndex integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import Forecast
from .const import ATTRIBUTION, DEFAULT_HORIZON, DOMAIN
from .coordinator import GruenstromIndexCoordinator
from .window import find_greenest_hours

if TYPE_CHECKING:
    from . import GruenstromIndexConfigEntry

PARALLEL_UPDATES = 0

ATTR_FORECAST = "forecast"
ATTR_FETCHED = "forecast_fetched"
ATTR_REFRESH_ERROR = "refresh_error"
CO2_UNIT = "gCO2eq/kWh"


def _greenest_hour_start(forecast: Forecast, now: datetime) -> datetime | None:
    greenest = find_greenest_hours(
        forecast.hours, now, duration=timedelta(hours=1), horizon=DEFAULT_HORIZON
    )
    return greenest.start


def _current(attribute: str) -> Callable[[Forecast, datetime], Any]:
    def value(forecast: Forecast, now: datetime) -> Any:
        hour = forecast.hour_at(now)
        return getattr(hour, attribute) if hour else None

    return value


@dataclass(frozen=True, kw_only=True)
class GruenstromIndexSensorDescription(SensorEntityDescription):
    """Describe a GrünstromIndex sensor."""

    value_fn: Callable[[Forecast, datetime], Any]
    with_forecast: bool = False


SENSORS: tuple[GruenstromIndexSensorDescription, ...] = (
    GruenstromIndexSensorDescription(
        key="gsi",
        translation_key="gsi",
        # Main feature of the device: the entity takes the device's name.
        name=None,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=_current("gsi"),
        with_forecast=True,
    ),
    GruenstromIndexSensorDescription(
        key="co2_g_standard",
        translation_key="co2_g_standard",
        native_unit_of_measurement=CO2_UNIT,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_current("co2_g_standard"),
    ),
    GruenstromIndexSensorDescription(
        key="co2_g_oekostrom",
        translation_key="co2_g_oekostrom",
        native_unit_of_measurement=CO2_UNIT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=_current("co2_g_oekostrom"),
    ),
    GruenstromIndexSensorDescription(
        key="greenest_hour",
        translation_key="greenest_hour",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_greenest_hour_start,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GruenstromIndexConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        GruenstromIndexSensor(coordinator, description) for description in SENSORS
    )


class GruenstromIndexSensor(
    CoordinatorEntity[GruenstromIndexCoordinator], SensorEntity
):
    """A sensor derived from the forecast."""

    entity_description: GruenstromIndexSensorDescription
    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True
    # The forecast list changes every hour; keep it out of the database.
    _unrecorded_attributes = frozenset({ATTR_FORECAST, ATTR_FETCHED})

    def __init__(
        self,
        coordinator: GruenstromIndexCoordinator,
        description: GruenstromIndexSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="STROMDAO GmbH",
            model="GrünstromIndex",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://corrently.io/books/grunstromindex",
        )

    @property
    @override
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data, dt_util.utcnow())

    @property
    @override
    def available(self) -> bool:
        """Unavailable once the forecast no longer covers the current hour."""
        return (
            super().available
            and self.coordinator.data.hour_at(dt_util.utcnow()) is not None
        )

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.entity_description.with_forecast:
            return None
        coordinator = self.coordinator
        now = dt_util.utcnow()
        return {
            ATTR_FORECAST: [hour.as_dict() for hour in coordinator.data.upcoming(now)],
            ATTR_FETCHED: coordinator.last_fetched,
            ATTR_REFRESH_ERROR: coordinator.last_error,
        }
