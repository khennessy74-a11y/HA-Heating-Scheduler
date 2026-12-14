# HA Heating Scheduler

A community Home Assistant heating scheduler project, developed on GitHub.

> **Status: development / pre-release.** The portable YAML candidate remains the working reference. The Python integration is being prepared for HACS custom-repository installation and is not yet approved for controlling a live heating system.

## HACS custom integration (in development)

The intended installation experience is:

1. Add this GitHub repository to HACS as a custom **Integration** repository.
2. Install Heating Scheduler and restart Home Assistant.
3. Open Settings → Devices & services → Add integration → Heating Scheduler.
4. Select the Home Assistant switch that controls the heating.
5. The integration will create and manage its own schedules, boost controls and timer.

**Current preview milestone:** HACS repository metadata, guided switch selection, a timed start/cancel controller, and automatic display-timer creation/reuse are in place on the development branch. The setup flow validates the selected switch and prevents configuring the same switch twice. Timed start checks the selected switch and timer, turns heating on, starts the countdown, and requests heating OFF if the timer cannot be armed. Manual OFF cancels the timer; timer completion requests heating OFF. Schedule mutations remain hard-disabled, and the dashboard is not yet installed automatically. These controller changes still require Home Assistant runtime tests before use with a live heater.

### Add as a HACS custom repository

1. Open HACS → Integrations.
2. Open the three-dot menu → Custom repositories.
3. Add `https://github.com/khennessy74-a11y/HA-Heating-Scheduler`.
4. Select **Integration** as the category and add it.
5. Find **Heating Scheduler**, download it, and restart Home Assistant.
6. Add the integration through Settings → Devices & services → Add integration.

This is a development preview, not a live-heating release. Do not install it alongside the YAML scheduler on the same physical switch.

## Portable YAML reference

The `portable/` folder contains the existing manual-install reference implementation:

- A Home Assistant package with helpers, scheduler scripts, four manual boost scripts, the Heating Display Timer, automations and timer handling.
- The complete main Heating Control dashboard section, including four boost tiles, the Heating Schedules launcher, direct Heating switch and remaining-time timer.
- Three scheduler pop-ups: Heating Control, Add/Edit and Manage Schedules.
- Dependency-first installation, rollback and release-gate documentation.

Start with **[portable/INSTALL.md](portable/INSTALL.md)**. The portable bundle is manual YAML; it is not installed by HACS.

## Portable candidate dependencies

**Backend:** Home Assistant timer support and [Scheduler Component](https://github.com/nielsfaber/scheduler-component) for the portable YAML candidate. The Python integration creates its own restorable display timer when one is not already present, or reuses the existing `timer.heating_display_timer` helper.

**Frontend cards:** [Expander Card](https://github.com/Alia5/lovelace-expander-card), [Bubble Card](https://github.com/Clooos/Bubble-Card), [Mushroom Cards](https://github.com/piitaya/lovelace-mushroom), [Auto-Entities](https://github.com/thomasloven/lovelace-auto-entities), [Button Card](https://github.com/custom-cards/button-card), [Super Text Input](https://github.com/skavan/super-text-input), [Card Mod](https://github.com/thomasloven/lovelace-card-mod), and [Layout Card](https://github.com/thomasloven/lovelace-layout-card).

## Safety / coexistence

Do not operate the YAML scheduler and Python integration against the same physical switch at the same time. Both systems could independently turn it OFF. Keep the working Home Assistant configuration unchanged while the integration is developed and tested on a separate instance and spare switch.

Heating control is not a substitute for electrical, over-temperature or hardware protection. Use appropriately rated switches and heaters, with independent safety controls.

See [portable/README.md](portable/README.md) for the YAML candidate overview and [ROADMAP.md](ROADMAP.md) for planned work.

## Support the project ☕

If this project is useful and you'd like to support its development, [buy me a coffee](https://buymeacoffee.com/khennessy74). Contributions are entirely optional.
