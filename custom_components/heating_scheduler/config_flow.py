"""Guided setup for the Heating Scheduler integration."""
from __future__ import annotations

import re

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import CONF_LABEL, CONF_TARGET, CONF_TIMER_ENTITY, DOMAIN


class HeatingSchedulerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one scheduler instance for a selected switch."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Ask the user to select the switch controlled by this instance."""
        errors: dict[str, str] = {}

        if user_input is not None:
            target = user_input[CONF_TARGET]

            if not isinstance(target, str) or not target.startswith("switch."):
                errors["base"] = "invalid_entity"
            elif self.hass.states.get(target) is None:
                errors["base"] = "missing_entity"
            else:
                await self.async_set_unique_id(target)
                self._abort_if_unique_id_configured()

                label = (user_input.get(CONF_LABEL) or "").strip() or "Heating"
                configured = self.hass.config_entries.async_entries(DOMAIN)
                reserved = {
                    item.data.get(CONF_TIMER_ENTITY)
                    for item in configured
                    if item.data.get(CONF_TIMER_ENTITY)
                }

                # Reuse the established shared timer name for the first setup.
                # Additional heating systems receive their own timer entity.
                timer_entity = "timer.heating_display_timer"
                if timer_entity in reserved:
                    suffix = re.sub(r"[^a-z0-9_]", "_", target.split(".", 1)[1].lower())
                    timer_entity = f"timer.heating_display_timer_{suffix}"
                    index = 2
                    while timer_entity in reserved:
                        timer_entity = f"timer.heating_display_timer_{suffix}_{index}"
                        index += 1

                return self.async_create_entry(
                    title=label,
                    data={
                        CONF_TARGET: target,
                        CONF_LABEL: label,
                        CONF_TIMER_ENTITY: timer_entity,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_TARGET): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="switch")
                ),
                vol.Optional(CONF_LABEL, default="Heating"): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )
