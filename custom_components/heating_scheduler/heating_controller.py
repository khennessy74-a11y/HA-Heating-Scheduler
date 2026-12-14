"""Fail-safe timed heating controller for a configured switch."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

import voluptuous as vol

from homeassistant.core import Event, HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import async_track_state_change_event

from .const import CONF_TARGET, CONF_TIMER_ENTITY, DOMAIN

_LOGGER = logging.getLogger(__name__)
SERVICE_START = "start"
SERVICE_CANCEL = "cancel"
MINUTES_MIN = 5
MINUTES_MAX = 240
MINUTES_STEP = 5
_REGISTERED = "_heating_control_services_registered"
_ACTIVE = "_active_boosts"


def _duration(minutes: int) -> str:
    """Format a minute count for timer.start."""
    return str(timedelta(minutes=minutes))


def _entry_for_call(hass: HomeAssistant, entry_id: str) -> tuple[Any, dict[str, Any]]:
    """Return a loaded Heating Scheduler entry and its runtime data."""
    entry = hass.config_entries.async_get_entry(entry_id)
    runtime = hass.data.get(DOMAIN, {}).get(entry_id)
    if entry is None or entry.domain != DOMAIN or runtime is None:
        raise ServiceValidationError("Unknown or unloaded Heating Scheduler entry")
    return entry, runtime


def async_register_heating_services(hass: HomeAssistant) -> None:
    """Register timed start/cancel services once."""
    storage = hass.data.setdefault(DOMAIN, {})
    if storage.get(_REGISTERED):
        return

    async def handle_start(call: ServiceCall) -> None:
        entry_id = call.data["entry_id"]
        _entry, runtime = _entry_for_call(hass, entry_id)
        target = runtime[CONF_TARGET]
        timer_entity = runtime[CONF_TIMER_ENTITY]
        minutes = call.data["minutes"]

        if type(minutes) is not int or not MINUTES_MIN <= minutes <= MINUTES_MAX or minutes % MINUTES_STEP:
            raise ServiceValidationError("Duration must be between 5 and 240 minutes in 5-minute steps")

        target_state = hass.states.get(target)
        timer_state = hass.states.get(timer_entity)
        if target_state is None or target_state.state in ("unknown", "unavailable"):
            raise ServiceValidationError("The selected heating switch is unavailable")
        if timer_state is None or timer_state.state in ("unknown", "unavailable"):
            raise ServiceValidationError(
                f"Required timer {timer_entity} is missing or unavailable"
            )
        if timer_state.state in ("active", "paused"):
            raise ServiceValidationError("The display timer is already running")

        active = hass.data[DOMAIN].setdefault(_ACTIVE, {})
        if entry_id in active:
            raise ServiceValidationError("A heating boost is already active for this system")

        # Persist boost intent before switching on so an interrupted startup
        # can recover safely instead of leaving heat running indefinitely.
        hass.config_entries.async_update_entry(
            _entry, data={**_entry.data, "boost_active": True}
        )
        active[entry_id] = {"target": target, "timer": timer_entity}
        try:
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": target}, blocking=True
            )
            await hass.services.async_call(
                "timer", "start",
                {"entity_id": timer_entity, "duration": _duration(minutes)},
                blocking=True,
            )
        except Exception as err:
            active.pop(entry_id, None)
            hass.config_entries.async_update_entry(
                _entry, data={**_entry.data, "boost_active": False}
            )
            # Cancel any partially armed timer and fail safe by requesting OFF.
            try:
                await hass.services.async_call(
                    "timer", "cancel", {"entity_id": timer_entity}, blocking=True
                )
            except Exception:
                _LOGGER.exception("Could not cancel timer after boost start failed")
            try:
                await hass.services.async_call(
                    "switch", "turn_off", {"entity_id": target}, blocking=True
                )
            except Exception:
                _LOGGER.exception("Could not turn heating off after timer start failed")
            raise ServiceValidationError(
                "Could not start the timed boost; heating OFF was requested"
            ) from err

    async def handle_cancel(call: ServiceCall) -> None:
        entry_id = call.data["entry_id"]
        _entry, runtime = _entry_for_call(hass, entry_id)
        target = runtime[CONF_TARGET]
        timer_entity = runtime[CONF_TIMER_ENTITY]
        active = hass.data[DOMAIN].setdefault(_ACTIVE, {})
        active.pop(entry_id, None)
        hass.config_entries.async_update_entry(
            _entry, data={**_entry.data, "boost_active": False}
        )

        # Heating OFF is the priority. Always attempt timer cancellation too.
        switch_error = None
        try:
            await hass.services.async_call(
                "switch", "turn_off", {"entity_id": target}, blocking=True
            )
        except Exception as err:
            switch_error = err
        try:
            await hass.services.async_call(
                "timer", "cancel", {"entity_id": timer_entity}, blocking=True
            )
        except Exception as err:
            if switch_error is None:
                raise ServiceValidationError(
                    "Heating OFF was requested, but the display timer could not be cancelled"
                ) from err
            _LOGGER.exception("Could not cancel display timer during heating cancellation")
        if switch_error is not None:
            raise ServiceValidationError(
                "Could not turn the selected heating switch off"
            ) from switch_error

    schema = vol.Schema({
        vol.Required("entry_id"): str,
        vol.Required("minutes"): vol.All(
            vol.Coerce(int),
            vol.Range(min=MINUTES_MIN, max=MINUTES_MAX),
            vol.In(tuple(range(MINUTES_MIN, MINUTES_MAX + 1, MINUTES_STEP))),
        ),
    })
    cancel_schema = vol.Schema({vol.Required("entry_id"): str})
    hass.services.async_register(DOMAIN, SERVICE_START, handle_start, schema=schema)
    hass.services.async_register(DOMAIN, SERVICE_CANCEL, handle_cancel, schema=cancel_schema)
    storage[_REGISTERED] = True


def async_setup_entry_controller(hass: HomeAssistant, entry_id: str) -> Any:
    """Attach manual-OFF and timer-finished cancellation listeners."""
    runtime = hass.data[DOMAIN][entry_id]
    target = runtime[CONF_TARGET]
    timer_entity = runtime[CONF_TIMER_ENTITY]
    active = hass.data[DOMAIN].setdefault(_ACTIVE, {})
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is not None and getattr(entry, "data", {}).get("boost_active") is True:
        active[entry_id] = {"target": target, "timer": timer_entity}

    @callback
    def on_switch_change(event: Event) -> None:
        """A manual OFF always cancels the active display timer."""
        new_state = event.data.get("new_state")
        old_state = event.data.get("old_state")
        if (
            event.data.get("entity_id") == target
            and new_state is not None
            and new_state.state == "off"
            and old_state is not None
            and old_state.state != "off"
        ):
            active.pop(entry_id, None)
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is not None:
                hass.config_entries.async_update_entry(
                    entry, data={**entry.data, "boost_active": False}
                )
            hass.async_create_task(hass.services.async_call(
                "timer", "cancel", {"entity_id": timer_entity}, blocking=True
            ))

    @callback
    def on_timer_finished(event: Event) -> None:
        """Only turn off heating when this entry owns its timer."""
        if event.data.get("entity_id") != timer_entity:
            return
        # This timer is dedicated to this heating system. Always request OFF
        # on completion, including a restored timer after a Home Assistant restart.
        active.pop(entry_id, None)
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is not None:
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, "boost_active": False}
            )
        hass.async_create_task(hass.services.async_call(
            "switch", "turn_off", {"entity_id": target}, blocking=True
        ))

    remove_state_listener = async_track_state_change_event(
        hass, [target], on_switch_change
    )
    remove_timer_listener = hass.bus.async_listen("timer.finished", on_timer_finished)

    def remove_listeners() -> None:
        remove_state_listener()
        remove_timer_listener()
        active.pop(entry_id, None)

    return remove_listeners



async def async_recover_interrupted_boost(hass: HomeAssistant, entry_id: str) -> None:
    """Fail safe if a persisted boost did not survive Home Assistant startup."""
    entry = hass.config_entries.async_get_entry(entry_id)
    runtime = hass.data.get(DOMAIN, {}).get(entry_id)
    if entry is None or runtime is None or entry.data.get("boost_active") is not True:
        return

    target = runtime[CONF_TARGET]
    timer_entity = runtime[CONF_TIMER_ENTITY]
    timer_state = hass.states.get(timer_entity)
    target_state = hass.states.get(target)

    # A live timer and an ON switch can continue normally; its completion
    # listener was registered before timer restoration.
    if (
        timer_state is not None
        and timer_state.state == "active"
        and target_state is not None
        and target_state.state == "on"
    ):
        return

    active = hass.data[DOMAIN].setdefault(_ACTIVE, {})
    active.pop(entry_id, None)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "boost_active": False}
    )

    if timer_state is not None and timer_state.state in ("active", "paused"):
        try:
            await hass.services.async_call(
                "timer", "cancel", {"entity_id": timer_entity}, blocking=True
            )
        except Exception:
            _LOGGER.exception("Could not cancel an interrupted heating timer")

    # If HA stopped between turning heat on and arming/restoring the timer,
    # or the timer elapsed while HA was offline, request heating OFF.
    try:
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": target}, blocking=True
        )
    except Exception:
        _LOGGER.exception("Could not turn heating off during boost recovery")
