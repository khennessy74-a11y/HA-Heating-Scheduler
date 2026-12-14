"""Timer platform tests: reuse existing helpers or create one managed timer."""
import importlib.util
from datetime import timedelta
from pathlib import Path
import sys
import types
import unittest

base = Path(__file__).resolve().parents[1] / "custom_components" / "heating_scheduler"
pkg = types.ModuleType("timer_platform_test_pkg")
pkg.__path__ = [str(base)]
sys.modules[pkg.__name__] = pkg

ha = types.ModuleType("homeassistant")
ha.__path__ = []
components = types.ModuleType("homeassistant.components")
components.__path__ = []
timer_component = types.ModuleType("homeassistant.components.timer")


class FakeTimer:
    @classmethod
    def from_yaml(cls, config):
        return ("timer-entity", config)


timer_component.Timer = FakeTimer
config_entries = types.ModuleType("homeassistant.config_entries")
config_entries.ConfigEntry = type("ConfigEntry", (), {})
const_module = types.ModuleType("homeassistant.const")
const_module.CONF_ID = "id"
const_module.CONF_NAME = "name"
core = types.ModuleType("homeassistant.core")
core.HomeAssistant = type("HomeAssistant", (), {})
entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
entity_platform.AddEntitiesCallback = object
helpers = types.ModuleType("homeassistant.helpers")
helpers.__path__ = []
sys.modules.update({
    "homeassistant": ha,
    "homeassistant.components": components,
    "homeassistant.components.timer": timer_component,
    "homeassistant.config_entries": config_entries,
    "homeassistant.const": const_module,
    "homeassistant.core": core,
    "homeassistant.helpers": helpers,
    "homeassistant.helpers.entity_platform": entity_platform,
})


def load(name):
    spec = importlib.util.spec_from_file_location(f"{pkg.__name__}.{name}", base / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


const = load("const")
platform = load("timer")


class TimerPlatformTests(unittest.IsolatedAsyncioTestCase):
    async def test_existing_timer_is_reused_without_duplicate_entity(self):
        hass = types.SimpleNamespace(
            states=types.SimpleNamespace(get=lambda entity_id: object())
        )
        entry = types.SimpleNamespace(data={
            const.CONF_TIMER_ENTITY: "timer.heating_display_timer",
            const.CONF_LABEL: "Heating",
        })
        added = []
        await platform.async_setup_entry(hass, entry, added.extend)
        self.assertEqual(added, [])

    async def test_missing_timer_creates_restorable_managed_entity(self):
        hass = types.SimpleNamespace(
            states=types.SimpleNamespace(get=lambda entity_id: None)
        )
        entry = types.SimpleNamespace(data={
            const.CONF_TIMER_ENTITY: "timer.heating_display_timer_boiler",
            const.CONF_LABEL: "Boiler",
        })
        added = []
        await platform.async_setup_entry(hass, entry, added.extend)
        self.assertEqual(len(added), 1)
        entity, config = added[0]
        self.assertEqual(entity, "timer-entity")
        self.assertEqual(config["id"], "heating_display_timer_boiler")
        self.assertEqual(config["name"], "Boiler Display Timer")
        self.assertEqual(config["duration"], timedelta(0))
        self.assertTrue(config["restore"])


if __name__ == "__main__":
    unittest.main()
