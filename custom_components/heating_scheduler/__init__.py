"""Heating Scheduler integration setup."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import CONF_LABEL, CONF_TARGET, CONF_TIMER_ENTITY, DOMAIN
from .heating_controller import (
    async_recover_interrupted_boost,
    async_register_heating_services,
    async_setup_entry_controller,
)
from .read_only_api import async_register_read_only_service
from .service_registration import async_register_schedule_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = ("timer",)

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register integration services once."""
    async_register_heating_services(hass)
    async_register_schedule_services(hass)
    async_register_read_only_service(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Add an owned display timer to entries created by earlier previews."""
    if entry.version > 2:
        return False
    if entry.version < 2:
        timer_entity = entry.data.get(CONF_TIMER_ENTITY)
        if not timer_entity:
            reserved = {
                item.data.get(CONF_TIMER_ENTITY)
                for item in hass.config_entries.async_entries(DOMAIN)
                if item.entry_id != entry.entry_id and item.data.get(CONF_TIMER_ENTITY)
            }
            timer_entity = "timer.heating_display_timer"
            if timer_entity in reserved:
                suffix = entry.data[CONF_TARGET].split(".", 1)[1]
                timer_entity = f"timer.heating_display_timer_{suffix}"
                index = 2
                while timer_entity in reserved:
                    timer_entity = f"timer.heating_display_timer_{suffix}_{index}"
                    index += 1
        hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, CONF_TIMER_ENTITY: timer_entity},
            version=2,
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load the selected switch and ensure its display timer exists."""
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        CONF_TARGET: entry.data[CONF_TARGET],
        CONF_LABEL: entry.data.get(CONF_LABEL, "Heating"),
        CONF_TIMER_ENTITY: entry.data.get(CONF_TIMER_ENTITY, "timer.heating_display_timer"),
    }
    # Register listeners before the Timer platform is loaded so a restored
    # timer that expires during startup cannot be missed.
    hass.data[DOMAIN][entry.entry_id]["remove_controller_listeners"] = (
        async_setup_entry_controller(hass, entry.entry_id)
    )
    # Register listeners before forwarding the Timer platform. This ensures
    # a restored timer cannot finish before its completion listener is attached.
    hass.data[DOMAIN][entry.entry_id]["remove_controller_listeners"] = (
        async_setup_entry_controller(hass, entry.entry_id)
    )

    if not await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS):
        runtime = hass.data[DOMAIN].pop(entry.entry_id, {})
        remove_listeners = runtime.get("remove_controller_listeners")
        if remove_listeners:
            remove_listeners()
        return False

    # Recover only after the timer platform has loaded and restored its state.
    await async_recover_interrupted_boost(hass, entry.entry_id)
    _LOGGER.info(
        "Heating Scheduler configured for %s with display timer %s",
        entry.data[CONF_TARGET],
        hass.data[DOMAIN][entry.entry_id][CONF_TIMER_ENTITY],
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload platforms and listeners without switching heating on or off."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False

    runtime = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if runtime:
        remove_listeners = runtime.get("remove_controller_listeners")
        if remove_listeners:
            remove_listeners()
    return True
