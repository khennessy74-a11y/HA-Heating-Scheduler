"""Persist and register integration-owned timers through Home Assistant's timer collection.

The built-in timer integration owns timer entities. This module adds managed
entries to its YAML collection and stores their definitions separately so they
are recreated after restart without editing configuration.yaml.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.timer.const import (
    CONF_DURATION,
    CONF_RESTORE,
    DATA_TIMER,
)
from homeassistant.const import CONF_ID, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_STORE_VERSION = 1
_STORE_KEY = f"{DOMAIN}_managed_timers"


async def async_ensure_timer(
    hass: HomeAssistant, entity_id: str, label: str
) -> bool:
    """Create a restorable timer if no entity/helper already exists.

    Returns True when a new managed timer definition was stored.
    Existing YAML/UI timers are reused and never overwritten.
    """
    if hass.states.get(entity_id) is not None:
        return False

    timer_data = hass.data.get(DATA_TIMER)
    if timer_data is None:
        raise HomeAssistantError("Home Assistant timer integration is not loaded")

    timer_id = entity_id.removeprefix("timer.")
    collection = timer_data.yaml_collection
    if timer_id in collection.data:
        return False

    store: Store[dict[str, Any]] = Store(hass, _STORE_VERSION, _STORE_KEY)
    stored = await store.async_load() or {"items": []}
    items = list(stored.get("items", []))
    known_ids = {item.get(CONF_ID) for item in items}

    if timer_id not in known_ids:
        items.append(
            {
                CONF_ID: timer_id,
                CONF_NAME: f"{label} Display Timer",
                CONF_DURATION: "0:00:00",
                CONF_RESTORE: True,
            }
        )
        await store.async_save({"items": items})

    # The timer integration's collection owns entity creation and lifecycle.
    # Merge with its current YAML timers so user-defined helpers are untouched.
    merged = list(collection.data.values())
    merged_ids = {item[CONF_ID] for item in merged}
    merged.extend(item for item in items if item[CONF_ID] not in merged_ids)
    if len(merged) != len(collection.data):
        await collection.async_load(merged)
        return True
    return False
