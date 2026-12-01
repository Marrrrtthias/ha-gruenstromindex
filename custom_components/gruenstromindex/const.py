"""Constants for the GrünstromIndex integration."""

from datetime import timedelta
import logging

DOMAIN = "gruenstromindex"
LOGGER = logging.getLogger(__package__)

CONF_ZIP_CODE = "zip_code"

UPDATE_INTERVAL = timedelta(hours=1)
DEFAULT_HORIZON = timedelta(hours=24)

ATTRIBUTION = "Data provided by STROMDAO GrünstromIndex (CC BY-NC-SA 4.0)"
