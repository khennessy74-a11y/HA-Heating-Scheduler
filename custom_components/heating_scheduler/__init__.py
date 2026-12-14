"""Heating Scheduler integration setup."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import CONF_LABEL, CONF_TARGET, DOMAIN
from .heating_controller import (
    async_register_heating_services,
    async_setup_entry_controller,
)
from .read_only_api import async_register_read_only_service
from .service_registration import async_register_schedule_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register integration services once."""
    async_register_heating_services(hass)
    async_register_schedule_services(hass)
    async_register_read_only_service(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load a selected heating switch and attach safe cancellation listeners."""
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        CONF_TARGET: entry.data[CONF_TARGET],
        CONF_LABEL: entry.data.get(CONF_LABEL, "Heating"),
    }
    hass.data[DOMAIN][entry.entry_id]["remove_controller_listeners"] = (
        async_setup_entry_controller(hass, entry.entry_id)
    )
    _LOGGER.info(
        "Heating Scheduler configured for %s",
        entry.data[CONF_TARGET],
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove listeners without changing the physical heating state."""
    runtime = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if runtime:
        remove_listeners = runtime.get("remove_controller_listeners")
        if remove_listeners:
            remove_listeners()
    return True
