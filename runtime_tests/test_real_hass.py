"""Disposable Home Assistant core test: no physical heating services."""
import pytest

from custom_components.heating_scheduler.const import DOMAIN
from custom_components.heating_scheduler.service_registration import schedule_writes_allowed
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry


async def setup_entry(hass, entry):
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)


async def unload_entry(hass, entry):
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.asyncio
async def test_real_hass_setup_unload_and_write_denial(hass, enable_custom_integrations):
    entry = MockConfigEntry(
        entry_id="disposable_test_entry", domain=DOMAIN,
        data={"target_entity": "switch.disposable_test", "timer_entity": "timer.heating_display_timer_disposable"},
        options={"enable_schedule_writes": True},
    )
    hass.states.async_set("switch.disposable_test", "off")
    await setup_entry(hass, entry)
    assert hass.data[DOMAIN][entry.entry_id]["target_entity"] == "switch.disposable_test"
    timer_state = hass.states.get("timer.heating_display_timer_disposable")
    assert timer_state is not None
    assert timer_state.attributes["restore"] is True
    for service in ("add_schedule", "edit_schedule", "remove_schedule"):
        assert hass.services.has_service(DOMAIN, service)
        payload = {"entry_id": entry.entry_id}
        if service in ("add_schedule", "edit_schedule"):
            payload.update({
                "name": "Test", "start": "06:30",
                "weekdays": ["mon"], "minutes": 15,
            })
        if service in ("edit_schedule", "remove_schedule"):
            payload["entity_id"] = "switch.schedule_test"
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(DOMAIN, service, payload, blocking=True)
    assert hass.states.get("switch.disposable_test").state == "off"
    assert not schedule_writes_allowed(hass, entry.entry_id)
    await unload_entry(hass, entry)
    assert entry.entry_id not in hass.data[DOMAIN]
    assert hass.states.get("switch.disposable_test").state == "off"


@pytest.mark.asyncio
async def test_repeated_entry_cycles_preserve_switch_and_denial(hass, enable_custom_integrations):
    entry = MockConfigEntry(
        entry_id="cycle_entry", domain=DOMAIN,
        data={"target_entity": "switch.cycle_dummy", "timer_entity": "timer.heating_display_timer_cycle"},
        options={"enable_schedule_writes": True},
    )
    hass.states.async_set("switch.cycle_dummy", "off")
    for _ in range(3):
        await setup_entry(hass, entry)
        assert not schedule_writes_allowed(hass, entry.entry_id)
        assert hass.states.get("switch.cycle_dummy").state == "off"
        assert hass.services.has_service(DOMAIN, "add_schedule")
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN, "add_schedule",
                {"entry_id": entry.entry_id, "name": "Blocked",
                 "start": "06:15", "weekdays": ["mon"], "minutes": 15},
                blocking=True,
            )
        await unload_entry(hass, entry)
        assert entry.entry_id not in hass.data[DOMAIN]
        assert hass.states.get("switch.cycle_dummy").state == "off"


@pytest.mark.asyncio
async def test_multiple_entries_remain_isolated(hass, enable_custom_integrations):
    entries = [
        MockConfigEntry(
            entry_id=f"isolated_{i}", domain=DOMAIN,
            data={"target_entity": f"switch.isolated_{i}", "timer_entity": f"timer.heating_display_timer_isolated_{i}"},
            options={},
        )
        for i in range(2)
    ]
    for entry in entries:
        hass.states.async_set(entry.data["target_entity"], "off")
        await setup_entry(hass, entry)
        assert hass.states.get(entry.data["timer_entity"]) is not None
    await unload_entry(hass, entries[0])
    assert entries[0].entry_id not in hass.data[DOMAIN]
    assert entries[1].entry_id in hass.data[DOMAIN]
    assert hass.states.get("switch.isolated_0").state == "off"
    assert hass.states.get("switch.isolated_1").state == "off"
    await unload_entry(hass, entries[1])
