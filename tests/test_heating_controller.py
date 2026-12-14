"""Timed heating controller tests using a small Home Assistant test double."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest

import voluptuous as vol

base = Path(__file__).resolve().parents[1] / "custom_components" / "heating_scheduler"
pkg = types.ModuleType("heating_controller_test_pkg")
pkg.__path__ = [str(base)]
sys.modules[pkg.__name__] = pkg

ha = types.ModuleType("homeassistant")
ha.__path__ = []
core = types.ModuleType("homeassistant.core")
core.Event = type("Event", (), {})
core.HomeAssistant = type("HomeAssistant", (), {})
core.ServiceCall = type("ServiceCall", (), {})
core.callback = lambda fn: fn
exceptions = types.ModuleType("homeassistant.exceptions")
exceptions.ServiceValidationError = type("ServiceValidationError", (Exception,), {})
helpers = types.ModuleType("homeassistant.helpers")
helpers.__path__ = []
event = types.ModuleType("homeassistant.helpers.event")
event.async_track_state_change_event = lambda hass, entities, callback: (lambda: None)
sys.modules.update({
    "homeassistant": ha,
    "homeassistant.core": core,
    "homeassistant.exceptions": exceptions,
    "homeassistant.helpers": helpers,
    "homeassistant.helpers.event": event,
})


def load(name):
    spec = importlib.util.spec_from_file_location(f"{pkg.__name__}.{name}", base / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


const = load("const")
controller = load("heating_controller")
TIMER = "timer.heating_display_timer"


class FakeServices:
    def __init__(self):
        self.handlers = {}
        self.calls = []

    def async_register(self, domain, name, handler, schema):
        self.handlers[(domain, name)] = (handler, schema)

    async def async_call(self, domain, service, data, blocking=False):
        self.calls.append((domain, service, data, blocking))


class FakeHass:
    def __init__(self, states):
        self.data = {const.DOMAIN: {
            "entry_a": {
                const.CONF_TARGET: "switch.heating",
                const.CONF_TIMER_ENTITY: TIMER,
            }
        }}
        self.states = types.SimpleNamespace(get=states.get)
        self.services = FakeServices()
        entry = types.SimpleNamespace(
            domain=const.DOMAIN,
            data={
                const.CONF_TARGET: "switch.heating",
                const.CONF_TIMER_ENTITY: TIMER,
                "boost_active": False,
            },
        )
        self.entry = entry
        self.config_entries = types.SimpleNamespace(
            async_get_entry=lambda entry_id: entry if entry_id == "entry_a" else None,
            async_update_entry=lambda item, data: setattr(item, "data", data),
        )


class HeatingControllerTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_timer_fails_before_switch_is_touched(self):
        states = {"switch.heating": types.SimpleNamespace(state="off")}
        hass = FakeHass(states)
        controller.async_register_heating_services(hass)
        handler, schema = hass.services.handlers[(const.DOMAIN, "start")]
        call = types.SimpleNamespace(data=schema({"entry_id": "entry_a", "minutes": 30}))
        with self.assertRaises(exceptions.ServiceValidationError):
            await handler(call)
        self.assertEqual(hass.services.calls, [])

    async def test_unavailable_heating_switch_fails_closed(self):
        states = {
            "switch.heating": types.SimpleNamespace(state="unavailable"),
            TIMER: types.SimpleNamespace(state="idle"),
        }
        hass = FakeHass(states)
        controller.async_register_heating_services(hass)
        handler, schema = hass.services.handlers[(const.DOMAIN, "start")]
        call = types.SimpleNamespace(data=schema({"entry_id": "entry_a", "minutes": 30}))
        with self.assertRaises(exceptions.ServiceValidationError):
            await handler(call)
        self.assertEqual(hass.services.calls, [])

    async def test_valid_start_turns_on_then_arms_timer(self):
        states = {
            "switch.heating": types.SimpleNamespace(state="off"),
            TIMER: types.SimpleNamespace(state="idle"),
        }
        hass = FakeHass(states)
        controller.async_register_heating_services(hass)
        handler, schema = hass.services.handlers[(const.DOMAIN, "start")]
        call = types.SimpleNamespace(data=schema({"entry_id": "entry_a", "minutes": 45}))
        await handler(call)
        self.assertEqual(
            [(domain, service) for domain, service, _, _ in hass.services.calls],
            [("switch", "turn_on"), ("timer", "start")],
        )
        self.assertEqual(
            hass.services.calls[1][2],
            {"entity_id": TIMER, "duration": "0:45:00"},
        )
        self.assertIn("entry_a", hass.data[const.DOMAIN][controller._ACTIVE])

    async def test_duration_must_be_five_minute_step(self):
        states = {
            "switch.heating": types.SimpleNamespace(state="off"),
            TIMER: types.SimpleNamespace(state="idle"),
        }
        hass = FakeHass(states)
        controller.async_register_heating_services(hass)
        _, schema = hass.services.handlers[(const.DOMAIN, "start")]
        for minutes in (4, 6, 241, "abc"):
            with self.subTest(minutes=minutes), self.assertRaises(vol.Invalid):
                schema({"entry_id": "entry_a", "minutes": minutes})

    async def test_interrupted_boost_with_idle_timer_requests_heating_off(self):
        states = {
            "switch.heating": types.SimpleNamespace(state="on"),
            TIMER: types.SimpleNamespace(state="idle"),
        }
        hass = FakeHass(states)
        hass.entry.data["boost_active"] = True
        await controller.async_recover_interrupted_boost(hass, "entry_a")
        self.assertFalse(hass.entry.data["boost_active"])
        self.assertEqual(
            [(domain, service) for domain, service, _, _ in hass.services.calls],
            [("switch", "turn_off")],
        )

    async def test_live_restored_timer_keeps_boost_running(self):
        states = {
            "switch.heating": types.SimpleNamespace(state="on"),
            TIMER: types.SimpleNamespace(state="active"),
        }
        hass = FakeHass(states)
        hass.entry.data["boost_active"] = True
        await controller.async_recover_interrupted_boost(hass, "entry_a")
        self.assertTrue(hass.entry.data["boost_active"])
        self.assertEqual(hass.services.calls, [])

    async def test_duplicate_boost_is_rejected(self):
        states = {
            "switch.heating": types.SimpleNamespace(state="off"),
            TIMER: types.SimpleNamespace(state="idle"),
        }
        hass = FakeHass(states)
        controller.async_register_heating_services(hass)
        handler, schema = hass.services.handlers[(const.DOMAIN, "start")]
        hass.data[const.DOMAIN][controller._ACTIVE] = {
            "entry_a": {"target": "switch.heating", "timer": TIMER}
        }
        call = types.SimpleNamespace(data=schema({"entry_id": "entry_a", "minutes": 30}))
        with self.assertRaises(exceptions.ServiceValidationError):
            await handler(call)
        self.assertEqual(hass.services.calls, [])


if __name__ == "__main__":
    unittest.main()
