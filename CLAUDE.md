# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Home Assistant custom integration (HACS) `marstek_local_api`. Talks to Marstek Venus C/D/E batteries over their official Local API: JSON-RPC over UDP (default port 30000). No cloud. Code lives in `custom_components/marstek_local_api/`.

## Commands

Unit tests (compatibility matrix only): `pytest test/test_compatibility.py`. No linter config, no build step.

- Manual device test (needs real batteries on LAN): `python test/test_tool.py discover --ip <ip>`. `set-test-schedules`, `clear-schedules` and `set-mode` change the real battery configuration. See `test/README.md`.
- Test on the live Home Assistant: `/deploy-khadas` (local skill, not committed; restarts HA, run only when asked).
- API discovery helper: `python test/discover_api.py`.
- Release wizard: `python tools/release.py` (inspects latest tag, bumps version, tags). See `tools/README.md`.
- CI (`.github/workflows/validate.yml`): HACS validation + hassfest. `release.yml` checks the manifest on release. Fix `manifest.json` / `hacs.json` carefully: both validators run on every push.
- Protocol reference: `docs/Marstek_Device_Open_API_EN_.Rev1.0.pdf` (convert with `markitdown`). Architecture notes: `docs/DESIGN.md`.

## Architecture

Data flow: `api.py` (UDP client) → `coordinator.py` (polling + aggregation) → entity platforms (`sensor.py`, `binary_sensor.py`, `button.py`) + `services.py`.

- **`api.py`**: `MarstekUDPClient`. Several clients on the same port share one UDP socket (module-level shared endpoint with refcount, `reuse_port` except on Windows), so every client can receive all messages. Handles retries (`MAX_RETRIES`, `COMMAND_TIMEOUT`) and broadcast discovery (`discover_devices`).
- **`coordinator.py`**: two coordinators.
  - `MarstekDataUpdateCoordinator`: one battery.
  - `MarstekMultiDeviceCoordinator`: one config entry holding many batteries; it also builds fleet aggregates (total capacity, average SoC, combined state, summed energy counters) exposed as the virtual "Marstek System" device (`MarstekAggregateSensor`, entities prefixed `system_`).
  - Polling is tiered: fast data (ES, battery) every update; slower data (PV, EM/CT, mode) at ~5x; Wi-Fi/device info at ~10x. Keep this in mind when adding a sensor: pick its tier.
  - On partial failure, previous data is preserved; the first refresh uses short timeouts/1 attempt.
- **`compatibility.py`**: `CompatibilityMatrix` scales raw values per `(hardware_version, firmware_version)`. Lookup takes the highest firmware entry `<=` the device firmware. Purpose: support the latest firmware only; drop old entries when obsolete. Value-scaling bugs (temperature, capacity) go here (see recent commits for FW 139 fixes). The coordinator rebuilds the matrix when firmware or model changes.
- **`config_flow.py`**: discovery, manual IP, and options flow (add/remove batteries, polling interval, rename). Single-battery entry vs multi-device entry matter: the "Marstek System" device only exists for the multi-device entry.
- **`sensor.py`**: `MarstekSensorEntityDescription` lists; three entity classes (single, multi-device, aggregate). Derived sensors (power in/out, battery state, available capacity) are computed here, not read from the API.
- **`const.py`**: API method names (`METHOD_*`), JSON-RPC error codes, timeouts, weekday bitmask for manual schedules.
- Translations: `strings.json` + `translations/`. `services.yaml` declares services implemented in `services.py` (manual schedules, passive mode).

## Gotchas

- Battery API port is not always the default 30000: read it from the config entry.
- Timeouts happen even when the device answers ping. One failed request does not mean the battery is down; retry.
- The default branch is `master`, not `main`.
- `docs/DESIGN.md` scaling table may be stale: `compatibility.py` is the source of truth.
- Firmware is immature; many "bugs" come from device responses. Missing fields in a payload are tolerated by design (sensors show unknown).
- Hardware version is parsed from the model string (`parse_hardware_version` in `compatibility.py`).
- README entity table documents polling multipliers and default intervals: update it when changing sensors or tiers.
