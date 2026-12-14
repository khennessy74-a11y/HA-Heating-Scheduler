"""Create the integration-owned display timer when one is not already present."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.components.timer import Timer
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ID, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_LABEL, CONF_TIMER_ENTITY, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Reuse a pre-existing timer or create the timer assigned at config flow."""
    entity_id = entry.data[CONF_TIMER_ENTITY]

    # Existing YAML/UI helpers are deliberately reused, never duplicated.
    if hass.states.get(entity_id) is not None:
        return

    timer_id = entity_id.removeprefix("timer.")
    label = entry.data.get(CONF_LABEL, "Heating")
    timer = Timer.from_yaml(
        {
            CONF_ID: timer_id,
            CONF_NAME: f"{label} Display Timer",
            "duration": timedelta(0),
            "restore": True,
        }
    )
    async_add_entities([timer])
