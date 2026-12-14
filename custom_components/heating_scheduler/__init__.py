"""Heating Scheduler integration setup.

The guided setup currently records the selected switch only. Physical heating
control and schedule mutations remain disabled until runtime safety tests pass.
"""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import CONF_LABEL, CONF_TARGET, DOMAIN
from .read_only_api import async_register_read_only_service
from .service_registration import async_register_schedule_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the integration's guarded services once."""
    async_register_schedule_services(hass)
    async_register_read_only_service(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load a configuration entry without operating the physical switch."""
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        CONF_TARGET: entry.data[CONF_TARGET],
        CONF_LABEL: entry.data.get(CONF_LABEL, "Heating"),
    }
    _LOGGER.info(
        "Heating Scheduler configured for %s; automatic heating control is not active yet",
        entry.data[CONF_TARGET],
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an entry without changing heating or schedule state."""
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return True
