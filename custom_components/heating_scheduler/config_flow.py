"""Guided setup for the Heating Scheduler integration."""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import selector

from .const import CONF_LABEL, CONF_TARGET, DOMAIN


class HeatingSchedulerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one scheduler instance for a selected switch."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Ask the user to select the switch controlled by this instance."""
        errors: dict[str, str] = {}

        if user_input is not None:
            target = user_input[CONF_TARGET]

            # The selector limits choices to switches; validate again at runtime.
            if not isinstance(target, str) or not target.startswith("switch."):
                errors["base"] = "invalid_entity"
            elif self.hass.states.get(target) is None:
                errors["base"] = "missing_entity"
            else:
                await self.async_set_unique_id(target)
                self._abort_if_unique_id_configured()

                label = (user_input.get(CONF_LABEL) or "").strip()
                return self.async_create_entry(
                    title=label or f"Heating Scheduler ({target})",
                    data={
                        CONF_TARGET: target,
                        CONF_LABEL: label or "Heating",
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
