# CarSight — Project Task Breakdown

> **Read CONTEXT.md first.** It has all constants, UUIDs, pin maps, thresholds, and module contracts.
> This file drives what to build and in what order.

---

## How to Use This File

Each task has a **status badge**, clear **acceptance criteria**, and **implementation notes**.
Work top-to-bottom. Do not skip to later phases — later tasks depend on earlier ones.

Status legend: `[ ]` = todo | `[x]` = done | `[~]` = in-progress | `[!]` = blocked

---

## Phase 0 — Repo & Tooling Setup

> Goal: One command installs everything. CI runs on every commit.

- [x] **T-00-01** — Initialise git repo with the folder structure from CONTEXT.md
  - `backend/`, `dashboard/`, `mobile/`, `hardware/`, `deploy/`, `docs/`
  - Add `.gitignore` for Python (`__pycache__`, `.venv`), Node (`node_modules`, `dist`), Flutter (`.dart_tool`, `build`)
  - **Done when:** `git status` is clean after first commit

- [x] **T-00-02** — Backend Python environment
  - `python3.11 -m venv .venv`; `pip install spidev dbus-python websockets pyyaml aiofiles pytest pytest-asyncio`
  - Create `backend/requirements.txt`
  - **Done when:** `pytest backend/tests/` runs (0 tests, no errors)

- [x] **T-00-03** — Dashboard scaffold
  - `npm create vite@latest dashboard -- --template react-ts`
  - Install `vitest`, `@testing-library/react`, `@testing-library/user-event`
  - Delete boilerplate (`App.css`, demo counter)
  - **Done when:** `npm run dev` serves blank page; `npm test` passes

- [x] **T-00-04** — Flutter app scaffold
  - `flutter create mobile --platforms android,ios`
  - Add `flutter_blue_plus` to `pubspec.yaml`
  - **Done when:** `flutter test` passes; app builds on a device

- [x] **T-00-05** — Shared config file
  - Create `backend/config/settings.yaml` using values from CONTEXT.md § Constants
  - Validate schema at startup; crash with a clear error if a key is missing
  - **Done when:** backend reads and prints config on first run

---

## Phase 1 — Hardware Abstraction Layer (HAL)

> Goal: Python can read real ADC values. All higher layers use a mock during development.

- [ ] **T-01-01** — Wire MCP3008 on breadboard
  - Follow pin map in CONTEXT.md § Hardware
  - Connect two potentiometers to CH0 and CH1
  - Verify wiper voltages with a multimeter at 0%, 50%, 100% positions
  - **Done when:** Multimeter reads ~0 V, ~1.65 V, ~3.3 V at each knob extreme

- [x] **T-01-02** — `hal/adc_mcp3008.py`
  - Class `AdcMcp3008` with method `read_channel(ch: int) -> int` returning 0–1023
  - Enable SPI via `raspi-config` or `dtparam=spi=on` in `/boot/config.txt`
  - Use `spidev`; bus 0, device 0, speed 1 MHz
  - **Done when:** `python -c "from hal.adc_mcp3008 import AdcMcp3008; a=AdcMcp3008(); print(a.read_channel(0))"` prints a number, knob changes it

- [x] **T-01-03** — `hal/mock_adc.py`
  - Same interface as `AdcMcp3008`; returns configurable values for testing
  - **Done when:** Unit tests in `backend/tests/test_hal.py` pass on a laptop (no Pi needed)

- [ ] **T-01-04** — TC-01: ADC read accuracy
  - Set each pot to min, 25%, 50%, 75%, max
  - Measure wiper voltage; compare expected ADC code (voltage / 3.3 × 1023) to actual read
  - **Pass:** within ±3 codes at all 5 points per channel

---

## Phase 2 — Sensor Service

> Goal: Raw ADC codes become filtered, calibrated engineering values with validity state.

- [x] **T-02-01** — `sensors/sensor_service.py`
  - Samples `AdcMcp3008` at 20 Hz using `asyncio` periodic task
  - Applies median-of-5 filter, then 4-sample moving average
  - Fault band check (see CONTEXT.md § ADC Bands): 3 consecutive out-of-band → FAULT
  - Applies linear calibration formula → fuel % and battery V
  - Publishes `SignalRecord(name, value, unit, status, source, timestamp)` to `state_store`
  - **Done when:** Unit test feeds mock ADC codes and asserts correct output values + statuses

- [ ] **T-02-02** — TC-02: Calibrated value accuracy
  - Set pot to known voltage (measure with multimeter); compare software reading
  - **Pass:** battery within ±0.1 V; fuel within ±1%

- [ ] **T-02-03** — TC-05 + TC-06: Fault detection
  - Disconnect pot wire → ADC reads 0–39 → FAULT within 1 s
  - Short to 3.3 V → ADC reads 984–1023 → FAULT within 1 s
  - **Pass:** `--` shown for affected gauge; other gauges unaffected

---

## Phase 3 — Simulation Engine

> Goal: Speed, RPM, and engine temp are generated in software, tagged SIMULATED.

- [x] **T-03-01** — `sim/vehicle_model.py`
  - Generates speed (0–180 km/h), RPM via gear table, engine temp (warm-up curve)
  - All values tagged `SIMULATED`
  - Runs at 20 Hz via asyncio task; pushes to state_store
  - **Done when:** Unit test asserts RPM is consistent with speed and selected gear; temp rises from cold start

- [ ] **T-03-02** — TC-04: Simulation model ranges
  - Speed in 0–180 range; RPM in idle–redline range per gear; temp rises then stabilises
  - **Pass:** No out-of-range values over a 60 s run

---

## Phase 4 — Core State Management

> Goal: Every consumer reads from one place; stale data is never shown as live.

- [x] **T-04-01** — `core/state_store.py`
  - Dictionary of `SignalRecord` keyed by signal name
  - `update(record)` — replaces entry, fires callbacks
  - `subscribe(callback)` — registers subscriber
  - Thread-safe (use `asyncio.Lock` or queue-based)
  - **Done when:** Unit test: update + subscribe fires callback with correct record

- [x] **T-04-02** — `core/freshness_monitor.py`
  - Runs at 10 Hz; for each record, if `now - timestamp > timeout` → set status to STALE
  - Timeouts from CONTEXT.md § Freshness Timeouts
  - **Done when:** Unit test: inject a LIVE record, advance mock clock past timeout, assert status = STALE

- [ ] **T-04-03** — TC-07: Stale data detection
  - Stop the sensor service; watch dashboard
  - **Pass:** affected gauges switch to STALE (grey, `--`) within 1 s

---

## Phase 5 — Warning Manager

> Goal: Warnings fire at correct thresholds, latch correctly, and clear only after hysteresis.

- [x] **T-05-01** — `warnings/warning_manager.py`
  - Subscribes to state_store changes
  - Evaluates all 5 warning rules from CONTEXT.md § Warning Thresholds
  - Each warning has: id, level (info/warning/critical), active, latched
  - Critical warnings latch until acknowledged; warning/info auto-clear with hysteresis
  - Publishes warning list to state_store (or dedicated channel)
  - **Done when:** Unit tests cover all 5 warning types with and without hysteresis

- [ ] **T-05-02** — TC-17: Fuel warnings + hysteresis
  - Dial fuel to 14% → warning fires. Dial to 4% → critical fires. Dial back to 16% → warning clears (not at 15.5%). Dial back to 6% → critical clears.
  - **Pass:** No flicker; clears only above hysteresis margin

- [ ] **T-05-03** — TC-18 + TC-19: Battery + overspeed
  - Same test pattern for battery voltage low/high and overspeed

---

## Phase 6 — Backend Comms: WebSocket Server

> Goal: Dashboard gets live JSON state at 10 Hz; backend restarts cleanly.

- [x] **T-06-01** — `comms/ws_server.py`
  - Serves `/` → built dashboard `dist/` files (static)
  - WebSocket at `/ws` — sends full state JSON at 10 Hz
  - Also sends on-change events (warnings, BLE connect/disconnect)
  - Accepts commands from dashboard: `ack_warning`, `set_theme`, `set_demo`
  - JSON format: see CONTEXT.md § WebSocket Message
  - **Done when:** `wscat -c ws://localhost:8080/ws` shows JSON updates at 10 Hz

- [x] **T-06-02** — `useVehicleSocket` hook (dashboard)
  - Connects to `ws://localhost:8080/ws`
  - Reconnects with exponential back-off on close
  - If no message for 1 s → marks all signals STALE locally
  - Provides `state`, `sendCommand(cmd)` to components
  - **Done when:** Vitest test: mock server goes away, hook calls `onStale` callback within 1 s

- [ ] **T-06-03** — TC-08: Backend crash recovery
  - Kill backend process; dashboard should show NO DATA within 1 s
  - systemd restarts backend; dashboard reconnects
  - **Pass:** No user action needed; cluster recovers within ~10 s

---

## Phase 7 — React Dashboard UI

> Goal: All 5 gauges visible, readable at arm's length, with correct colours and warning panel.

- [x] **T-07-01** — SVG gauge components
  - `Speedometer` — 0–180 km/h, needle animates with CSS transform
  - `Tachometer` — 0–8000 RPM, red zone above 6500
  - `FuelGauge` — 0–100%, amber warning below 15%, red below 5%
  - `BatteryGauge` — 9–16 V
  - `TemperatureGauge` — 60–130 °C
  - Each shows `--` and grey needle when status = STALE or FAULT
  - Each shows small `SIM` badge when status = SIMULATED
  - **Done when:** Vitest snapshot tests pass; Storybook or standalone dev page shows all gauges

- [x] **T-07-02** — `WarningPanel` component
  - Lists active warnings sorted by severity (critical first)
  - Critical = red, warning = amber, info = blue/white
  - Acknowledge button sends `ack_warning` command
  - **Done when:** Unit test: inject warning list, assert correct colours and sort order

- [x] **T-07-03** — `NavigationPanel` component
  - Shows manoeuvre icon (arrow SVG per type), distance, street name
  - Hidden when no active instruction
  - **Done when:** Unit test: inject nav data, assert correct icon and text

- [x] **T-07-04** — `StatusBar`, `TripPanel`, `DiagnosticsScreen`
  - StatusBar: BLE icon (green/grey), clock, day/night toggle
  - TripPanel: distance, duration, avg speed, max speed
  - DiagnosticsScreen: shown at boot until backend reports `ready`; lists pass/fail per subsystem
  - **Done when:** Vitest tests pass for each; DiagnosticsScreen hides on backend `ready` message

- [x] **T-07-05** — Day/Night themes
  - Two CSS themes; identical warning colours in both
  - Toggle via `set_theme` command or by schedule
  - **Done when:** TC-23 passes (all values and warning colours readable in both modes)

- [ ] **T-07-06** — TC-03: All gauges displayed
  - Full system running; visually confirm all 5 gauges show values with units
  - **Pass:** Speed, RPM, fuel, battery, temp all visible

---

## Phase 8 — BLE GATT Server

> Goal: Pi advertises CarSight service; phone can connect and receive telemetry.

- [x] **T-08-01** — `comms/ble/codec.py`
  - `encode_telemetry(state) -> bytes` — 18-byte little-endian pack (see CONTEXT.md § BLE Formats)
  - `encode_fuel(state) -> bytes` — 4-byte pack
  - `encode_device_status(state) -> bytes` — 8-byte pack
  - `decode_navigation(data: bytes) -> NavInstruction` — validates, raises on invalid
  - **Done when:** Unit tests cover each codec function; invalid nav writes raise `ValueError`

- [x] **T-08-02** — `comms/ble/gatt_server.py`
  - Registers CarSight GATT service with BlueZ via D-Bus
  - UUIDs, properties from CONTEXT.md § BLE GATT Profile
  - Pushes telemetry notify at 5 Hz, fuel on change ≥ 0.5% or every 1 s
  - Device status notify on change
  - Navigation write handler → validates → nav_manager
  - **Done when:** `nRF Connect` app discovers CarSight, subscribes, sees values updating at 5 Hz

- [ ] **T-08-03** — TC-09 + TC-10 + TC-11: GATT discovery + notify rates
  - Connect nRF Connect; subscribe to telemetry; count notifications over 10 s
  - **Pass:** 50 ± 5 telemetry notifications; fuel notified on each ≥ 0.5% step

- [ ] **T-08-04** — TC-12 + TC-13: Navigation writes
  - Write each of 9 manoeuvre codes via nRF Connect; confirm dashboard shows correct icon
  - Write malformed packet; confirm ATT error returned and dashboard unchanged
  - **Pass:** All valid writes appear within 300 ms; invalid writes rejected

---

## Phase 9 — Flutter Mobile App

> Goal: Phone connects, shows live data, sends navigation, reconnects automatically.

- [ ] **T-09-01** — `BleService` + `ConnectionManager`
  - Scan for CarSight service UUID
  - Connect, request MTU 185
  - Subscribe to telemetry, fuel, device status
  - Auto-reconnect within 10 s of link loss
  - **Done when:** Widget test with mock BLE shows Connected → Disconnected → Reconnecting → Connected states

- [ ] **T-09-02** — `Codec` (Dart)
  - Mirrors Python codec; decodes all three notify packets; encodes navigation write
  - Tracks sequence numbers; logs gaps
  - **Done when:** `flutter test` unit tests pass for all encode/decode cases

- [ ] **T-09-03** — Live data screen
  - Shows speed, RPM, fuel, battery, temp
  - Shows STALE/FAULT states for each signal
  - Shows active warnings
  - **Done when:** Widget test with mock data stream shows correct values and states

- [ ] **T-09-04** — Navigation sender screen
  - Picker for manoeuvre type, distance slider/input, street name text field
  - "Send" button encodes and writes to GATT characteristic
  - Sample route playback for demos
  - **Done when:** `flutter test` integration test sends 9 manoeuvre types and asserts no codec errors

- [ ] **T-09-05** — TC-14 + TC-15 + TC-16: Connect, disconnect, offline
  - App connects, Bluetooth off then on → reconnects in < 10 s
  - Pi phone disconnect → cluster keeps running; nav instruction clears
  - All of TC-03, TC-10, TC-12 pass with Wi-Fi and Ethernet off
  - **Pass:** All three test cases green

---

## Phase 10 — Additional Features (AF-01 to AF-08)

> Only start this phase after all 16 mandatory FRs (TC-01–TC-16) pass.

- [ ] **T-10-01** — AF-01: Startup diagnostics (`diag/startup_diagnostics.py`)
  - Checks: SPI/ADC responds, BlueZ adapter present, config file valid, log storage writable
  - Reports pass/fail per subsystem; displayed on DiagnosticsScreen until backend ready
  - **Done when:** TC-20 passes (normal boot = all pass; unplugged ADC = ADC fail, app still starts)

- [ ] **T-10-02** — AF-05: Trip computer (`trip/trip_computer.py`)
  - Integrates speed (km/h) over time (seconds) → distance (km)
  - Tracks duration, average speed, max speed
  - Reset command from dashboard
  - **Done when:** TC-21 passes (60 km/h for 60 s → 1.00 km ± 0.05 km)

- [ ] **T-10-03** — AF-06: Data logger (`logging/data_logger.py`)
  - SQLite database in `/var/log/carsight/`
  - Signal rows at 1 Hz; warning events; BLE connect/disconnect events; all with timestamps
  - **Done when:** TC-22 passes (inspect SQLite after 60 s run; rows present, timestamps valid)

- [ ] **T-10-04** — AF-08: Demo mode (`sim/demo_player.py`)
  - Scripted scenarios: low fuel, overspeed, overheating, sensor fault
  - All demo values tagged DEMO; DEMO MODE banner shown on dashboard and in BLE telemetry flag
  - Live ADC values not mixed with demo values
  - Activated via `set_demo` command from dashboard or CLI flag
  - **Done when:** TC-24 passes

---

## Phase 11 — Deployment & Endurance

> Goal: Pi boots to cluster unattended. Runs 2 hours without failure.

- [ ] **T-11-01** — systemd service unit (`deploy/carsight-backend.service`)
  - `Restart=always`, `RestartSec=5`
  - Starts after `network.target` and `bluetooth.target`
  - **Done when:** `sudo systemctl enable --now carsight-backend` and Pi reboots → backend auto-starts

- [ ] **T-11-02** — Chromium kiosk autostart (`deploy/kiosk.sh` + autostart entry)
  - Starts after desktop session; opens `http://localhost:8080` in kiosk mode (no toolbar, no cursor)
  - Shows DiagnosticsScreen until backend WebSocket is ready
  - **Done when:** Pi reboots → dashboard visible on HDMI display within 60 s

- [ ] **T-11-03** — TC-26: Boot time
  - Cold boot; stopwatch to dashboard visible
  - **Pass:** Dashboard visible with diagnostics within 60 s

- [ ] **T-11-04** — TC-27: Endurance run
  - Leave system running 2 hours: pot turning, phone connecting/disconnecting, demo mode toggling
  - Monitor memory with `htop`; check SQLite row count
  - **Pass:** No crash, no freeze; memory growth under 10%

- [ ] **T-11-05** — TC-25: End-to-end latency
  - Turn pot sharply 20 times; backend timestamps ADC sample; note when render sequence number increments
  - **Pass:** 95% of updates within 200 ms

---

## Phase 12 — Final Polish & Demo Prep

- [ ] **T-12-01** — Move hardware to perfboard; add header connectors for pots
- [ ] **T-12-02** — Label knobs "FUEL" and "BATTERY"; label display stand
- [ ] **T-12-03** — Write `docs/demo-script.md` — step-by-step walthrough of every requirement for evaluators
- [ ] **T-12-04** — Run full 27-test acceptance checklist; fill in results table in `docs/test-results.md`
- [ ] **T-12-05** — Tag `v1.0.0` release on GitHub; ensure README covers setup, wiring, and running

---

## Quick Reference: Module → Task Mapping

| Module | Task |
|--------|------|
| `hal/adc_mcp3008.py` | T-01-02 |
| `sensors/sensor_service.py` | T-02-01 |
| `sim/vehicle_model.py` | T-03-01 |
| `sim/demo_player.py` | T-10-04 |
| `core/state_store.py` | T-04-01 |
| `core/freshness_monitor.py` | T-04-02 |
| `warnings/warning_manager.py` | T-05-01 |
| `nav/nav_manager.py` | T-08-02 (created inline) |
| `trip/trip_computer.py` | T-10-02 |
| `diag/startup_diagnostics.py` | T-10-01 |
| `comms/ws_server.py` | T-06-01 |
| `comms/ble/codec.py` | T-08-01 |
| `comms/ble/gatt_server.py` | T-08-02 |
| `logging/data_logger.py` | T-10-03 |
| Dashboard `useVehicleSocket` | T-06-02 |
| Dashboard gauge components | T-07-01 |
| Flutter `BleService` | T-09-01 |
| Flutter `Codec` | T-09-02 |
