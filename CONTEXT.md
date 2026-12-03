# CarSight — Project Context

> Single source of truth. Read this file at the start of every coding session.
> Never re-read the PDF. All constants, UUIDs, pin maps, formats, and contracts live here.

---

## 1. Project in One Paragraph

CarSight is a Raspberry Pi 4 digital instrument cluster (React dashboard in Chromium kiosk) paired with a Flutter mobile app over BLE. Two potentiometers simulate fuel level and battery voltage via an MCP3008 ADC over SPI. Speed, RPM, and engine temperature are software-simulated. A Python asyncio backend owns all state and pushes it to the dashboard over WebSocket and to the phone over BLE GATT. The cluster works fully offline and without the phone.

---

## 2. Repository Structure

```
carsight/
├── backend/
│   ├── hal/            adc_mcp3008.py, mock_adc.py
│   ├── sensors/        sensor_service.py
│   ├── sim/            vehicle_model.py, demo_player.py
│   ├── core/           state_store.py, freshness_monitor.py
│   ├── warnings/       warning_manager.py
│   ├── nav/            nav_manager.py
│   ├── trip/           trip_computer.py
│   ├── diag/           startup_diagnostics.py
│   ├── comms/
│   │   ├── ws_server.py
│   │   └── ble/        gatt_server.py, codec.py
│   ├── logging/        data_logger.py
│   ├── config/         settings.yaml
│   └── tests/
├── dashboard/          React 18 + TypeScript, Vite, Vitest
├── mobile/             Flutter 3 + Dart, flutter_blue_plus
├── hardware/           schematic, pin map, BOM, photos
├── deploy/             systemd units, kiosk autostart
└── docs/               architecture, GATT, formats, test results
```

---

## 3. Tech Stack

| Layer | Technology |
|-------|-----------|
| OS | Raspberry Pi OS 64-bit, BlueZ, SPI enabled |
| Backend language | Python 3.11+, asyncio |
| Backend libs | spidev, dbus-python, websockets, pyyaml, aiofiles |
| Backend test | pytest, pytest-asyncio |
| Backend db | SQLite (logging only) |
| Backend process | systemd, `Restart=always` |
| Dashboard | React 18, TypeScript, Vite |
| Dashboard test | Vitest, @testing-library/react |
| Dashboard render | Chromium kiosk at http://localhost:8080 |
| Mobile | Flutter 3, Dart |
| Mobile BLE | flutter_blue_plus |
| Mobile test | flutter test |
| BLE inspection | nRF Connect app |
| Hardware calibration | Digital multimeter |

---

## 4. Hardware

### Pin Map: MCP3008 ↔ Raspberry Pi 4

| MCP3008 Pin | Signal | RPi 4 Header Pin |
|-------------|--------|-----------------|
| 16 VDD | 3.3 V supply | Pin 1 |
| 15 VREF | ADC reference | Pin 17 |
| 14 AGND | Analog ground | Pin 6 |
| 13 CLK | SPI clock | Pin 23 (GPIO 11, SCLK) |
| 12 DOUT | MISO | Pin 21 (GPIO 9) |
| 11 DIN | MOSI | Pin 19 (GPIO 10) |
| 10 CS/SHDN | Chip select | Pin 24 (GPIO 8, CE0) |
| 9 DGND | Digital ground | Pin 25 |
| 1 CH0 | Fuel pot wiper | Pot 1 wiper |
| 2 CH1 | Battery pot wiper | Pot 2 wiper |
| 3–8 CH2–CH7 | Unused | Tie to GND |

**SPI config:** bus 0, device 0 (CE0), clock 1 MHz
**Enable SPI:** `dtparam=spi=on` in `/boot/config.txt`

### Potentiometer Wiring (each)
- Top of pot → 3.3 V through 1 kΩ resistor
- Bottom of pot → GND through 1 kΩ resistor
- Wiper → MCP3008 channel input + 1 MΩ pull-down to GND + 100 nF cap to GND
- Pot value: 10 kΩ linear

### MCP3008 Decoupling
- 100 nF ceramic cap between VDD and GND

---

## 5. Signal Record (the universal data type)

Every signal in the system is one `SignalRecord`:

```python
@dataclass
class SignalRecord:
    name: str           # e.g. "fuel", "speed", "battery"
    value: float        # engineering units
    unit: str           # "%", "km/h", "V", "RPM", "°C"
    status: str         # "LIVE" | "SIMULATED" | "STALE" | "FAULT" | "DEMO"
    source: str         # "adc" | "sim" | "demo" | "nav"
    timestamp: float    # time.monotonic()
```

| Status | Dashboard behaviour |
|--------|-------------------|
| LIVE | Normal value |
| SIMULATED | Value + small `SIM` badge |
| STALE | Grey gauge, `--`, NO DATA label |
| FAULT | `--` + SENSOR FAULT warning |
| DEMO | Value + DEMO MODE banner |

---

## 6. Signal Definitions

| Signal name | Unit | Source | Freshness timeout |
|-------------|------|--------|------------------|
| `fuel` | % | ADC CH0 | 500 ms |
| `battery` | V | ADC CH1 | 500 ms |
| `speed` | km/h | Sim | 500 ms |
| `rpm` | RPM | Sim | 500 ms |
| `engine_temp` | °C | Sim | 500 ms |
| `nav` | — | Phone via BLE | 30 s |

---

## 7. ADC Code Bands

| ADC Code Range | Meaning | Software Status |
|----------------|---------|----------------|
| 0 – 39 | Wire broken / shorted to GND | FAULT |
| 40 – 84 | Below calibrated min (tolerance) | LIVE, clamped to min |
| 85 – 938 | Normal range | LIVE |
| 939 – 983 | Above calibrated max (tolerance) | LIVE, clamped to max |
| 984 – 1023 | Shorted to 3.3 V | FAULT |

**Rule:** FAULT only after 3 consecutive out-of-band samples.

### Calibration Formula
```
value = v_min + (code - code_min) / (code_max - code_min) × (v_max - v_min)
```

| Channel | Signal | v_min | v_max | code_min | code_max |
|---------|--------|-------|-------|----------|----------|
| CH0 | Fuel | 0% | 100% | 85 | 938 |
| CH1 | Battery | 9.0 V | 16.0 V | 85 | 938 |

### Filter Pipeline (per channel)
1. Median of last 5 samples
2. 4-sample moving average of median output
3. Fault band check (3 consecutive)
4. Calibration formula → engineering value

---

## 8. Warning Thresholds

All values live in `backend/config/settings.yaml`. Do not hard-code them.

| Warning ID | Signal | Warning level | Critical level | Hysteresis | Auto-clear? |
|------------|--------|--------------|----------------|-----------|------------|
| `FUEL_LOW` | fuel | ≤ 15% | ≤ 5% | 2% | Yes |
| `BATT_LOW` | battery | < 11.8 V | < 11.0 V | 0.2 V | Yes |
| `BATT_HIGH` | battery | > 14.8 V | > 15.2 V | 0.2 V | Yes |
| `TEMP_HIGH` | engine_temp | > 105 °C | > 115 °C | 3 °C | Yes |
| `OVERSPEED` | speed | > 80 km/h (configurable) | — | 3 km/h | Yes |
| `SENSOR_FAULT` | fuel or battery | — | FAULT status | — | Auto on recovery |

**Hysteresis rule:** A warning clears only when the value moves back past the threshold BY the hysteresis margin (prevents flicker).

**Latching:** Critical warnings stay active until acknowledged via `ack_warning` command even if value recovers.

---

## 9. Task Rates (asyncio periodic tasks)

| Task | Rate | Notes |
|------|------|-------|
| ADC sampling | 20 Hz | sensor_service |
| Simulation step | 20 Hz | vehicle_model |
| Freshness check | 10 Hz | freshness_monitor |
| WebSocket publish | 10 Hz + on-change | ws_server |
| BLE telemetry notify | 5 Hz | gatt_server |
| BLE fuel notify | On-change ≥ 0.5% or max 1 s | gatt_server |
| Data logging | 1 Hz | data_logger |

---

## 10. WebSocket Message Format

**Backend → Dashboard (10 Hz + on-change):**
```json
{
  "type": "state",
  "seq": 18452,
  "ts": 1764751200123,
  "signals": {
    "fuel":    { "v": 42.5,  "u": "%",    "st": "LIVE",      "age": 35 },
    "battery": { "v": 12.61, "u": "V",    "st": "LIVE",      "age": 35 },
    "speed":   { "v": 64.2,  "u": "km/h", "st": "SIMULATED", "age": 40 },
    "rpm":     { "v": 3200,  "u": "RPM",  "st": "SIMULATED", "age": 40 },
    "engine_temp": { "v": 88.0, "u": "°C", "st": "SIMULATED", "age": 40 }
  },
  "warnings": [
    { "id": "FUEL_LOW", "level": "warning", "latched": false }
  ],
  "nav": { "manoeuvre": "left", "distance_m": 350, "street": "MG Road" },
  "ble": { "connected": true },
  "mode": "normal"
}
```

**Dashboard → Backend (commands only):**
```json
{ "type": "ack_warning", "id": "FUEL_LOW" }
{ "type": "set_theme", "theme": "night" }
{ "type": "set_demo", "active": true }
```

---

## 11. BLE GATT Profile

**Device name:** `CarSight`
**Role:** Raspberry Pi = peripheral/server; Phone = central/client
**Base UUID:** `4f0a0000-6c2b-4d1e-9a3f-2b7c8e5d1a60`

| Characteristic | UUID | Properties | Size |
|---------------|------|-----------|------|
| CarSight Service | `4f0a0000-…` | Primary service | — |
| Telemetry | `4f0a0001-…` | Read, Notify (5 Hz) | 18 bytes |
| Fuel level | `4f0a0002-…` | Read, Notify (on-change or 1 s) | 4 bytes |
| Device status | `4f0a0003-…` | Read, Notify (on-change) | 8 bytes |
| Navigation write | `4f0a0004-…` | Write with response | 7–55 bytes |

**MTU:** Phone requests 185 bytes. Telemetry kept to 18 bytes to fit default 20-byte if MTU negotiation fails.

---

## 12. BLE Binary Formats (all little-endian)

### Telemetry — 18 bytes

| Offset | Type | Field | Encoding |
|--------|------|-------|---------|
| 0 | uint8 | Format version | = 1 |
| 1 | uint8 | Validity flags | bit0=speed, 1=rpm, 2=temp, 3=battery, 4=fuel valid; bit5=demo |
| 2 | uint16 | Sequence number | Wraps at 65535 |
| 4 | uint16 | Speed | × 0.1 km/h |
| 6 | uint16 | RPM | rev/min |
| 8 | int16 | Engine temp | × 0.1 °C |
| 10 | uint16 | Battery voltage | mV |
| 12 | uint16 | Fuel level | × 0.1% |
| 14 | uint32 | Pi uptime | ms |

### Fuel Level — 4 bytes

| Offset | Type | Field | Notes |
|--------|------|-------|-------|
| 0 | uint16 | Fuel | × 0.1% |
| 2 | uint8 | Status | 0=LIVE, 1=SIMULATED, 2=STALE, 3=FAULT |
| 3 | uint8 | Warning level | 0=none, 1=warning, 2=critical |

### Device Status — 8 bytes

| Offset | Type | Field | Notes |
|--------|------|-------|-------|
| 0 | uint8 | Format version | = 1 |
| 1 | uint8 | Mode | 0=normal, 1=demo |
| 2 | uint8 | Sensor health | bit0=fuel OK, bit1=battery OK |
| 3 | uint8 | Diagnostics result | bit per subsystem pass |
| 4 | uint16 | Active warnings bitmask | bit per warning ID |
| 6 | uint16 | Backend version | |

### Navigation Write — 7 to 55 bytes

| Offset | Type | Field | Notes |
|--------|------|-------|-------|
| 0 | uint8 | Format version | = 1 |
| 1 | uint8 | Manoeuvre | 0=clear, 1=straight, 2=left, 3=right, 4=slight-left, 5=slight-right, 6=U-turn, 7=roundabout, 8=arrive |
| 2 | uint32 | Distance to manoeuvre | metres, max 1,000,000 |
| 6 | uint8 | Street name length (n) | 0–48 |
| 7 | n bytes | Street name | UTF-8 |

**Validation rules (reject with ATT application error if any fail):**
- Version ≠ 1
- Manoeuvre code > 8
- Length byte ≠ actual remaining bytes
- Street name not valid UTF-8

---

## 13. Non-Functional Targets (must pass acceptance)

| ID | Target |
|----|--------|
| NFR-01 | Pot change → dashboard within 200 ms (95th percentile) |
| NFR-02 | ADC 20 Hz; dashboard 10 Hz; gauges animate smoothly |
| NFR-03 | BLE telemetry 5 Hz; nav write → dashboard within 300 ms |
| NFR-04 | Stale flagged within 1 s of source stopping |
| NFR-05 | Dashboard visible within 60 s of power-on |
| NFR-06 | 2-hour continuous run; no crash, memory growth, or freeze |
| NFR-07 | Backend auto-restarts; dashboard reconnects without user action |
| NFR-08 | Battery ±0.1 V; fuel ±1% |

---

## 14. settings.yaml Schema (source of all constants)

```yaml
thresholds:
  fuel:
    warning: 15.0      # %
    critical: 5.0      # %
    hysteresis: 2.0    # %
  battery_low:
    warning: 11.8      # V
    critical: 11.0     # V
    hysteresis: 0.2    # V
  battery_high:
    warning: 14.8      # V
    critical: 15.2     # V
    hysteresis: 0.2    # V
  engine_temp:
    warning: 105.0     # °C
    critical: 115.0    # °C
    hysteresis: 3.0    # °C
  overspeed:
    limit: 80.0        # km/h
    hysteresis: 3.0    # km/h

calibration:
  fuel:
    code_min: 85
    code_max: 938
    v_min: 0.0
    v_max: 100.0
  battery:
    code_min: 85
    code_max: 938
    v_min: 9.0
    v_max: 16.0

timeouts:
  adc_freshness_ms: 500
  sim_freshness_ms: 500
  nav_freshness_ms: 30000
  ws_stale_ms: 1000

rates:
  adc_hz: 20
  sim_hz: 20
  freshness_hz: 10
  ws_publish_hz: 10
  ble_notify_hz: 5
  log_hz: 1

ble:
  device_name: "CarSight"
  base_uuid: "4f0a0000-6c2b-4d1e-9a3f-2b7c8e5d1a60"

server:
  host: "localhost"
  port: 8080
```

---

## 15. Data Flow (strict, no shortcuts)

```
Potentiometers
  → MCP3008 (SPI, 20 Hz)
    → sensor_service (filter + calibrate)
      → state_store (single owner of all state)
        → freshness_monitor (marks STALE)
        → warning_manager (fires/clears warnings)
        → ws_server (pushes JSON at 10 Hz → React dashboard)
        → gatt_server (pushes BLE notifies at 5 Hz → Flutter app)
        → data_logger (writes SQLite at 1 Hz)

vehicle_model (sim, 20 Hz) → state_store
demo_player (scripted) → state_store

Flutter app writes navigation → gatt_server validates → nav_manager → state_store → dashboard
Dashboard sends ack_warning / set_theme / set_demo → ws_server → state_store
```

**Rule:** Dashboard and phone are consumers only. They never write to each other. The phone never reads from the WebSocket. The dashboard never reads from BLE.

---

## 16. 27 Test Cases (acceptance checklist)

| TC | Test name | Phase |
|----|-----------|-------|
| TC-01 | ADC read accuracy | Phase 1 |
| TC-02 | Calibrated value accuracy | Phase 2 |
| TC-03 | All gauges displayed | Phase 7 |
| TC-04 | Simulation model ranges | Phase 3 |
| TC-05 | Sensor wire disconnected | Phase 2 |
| TC-06 | Sensor shorted to 3.3 V | Phase 2 |
| TC-07 | Stale data detection | Phase 4 |
| TC-08 | Backend crash recovery | Phase 6 |
| TC-09 | GATT service discovery | Phase 8 |
| TC-10 | Telemetry notifications | Phase 8 |
| TC-11 | Fuel notifications | Phase 8 |
| TC-12 | Navigation write — valid | Phase 8 |
| TC-13 | Navigation write — invalid | Phase 8 |
| TC-14 | App connect and reconnect | Phase 9 |
| TC-15 | Phone disconnect | Phase 9 |
| TC-16 | Offline operation | Phase 9 |
| TC-17 | Fuel warnings + hysteresis | Phase 5 |
| TC-18 | Battery warnings | Phase 5 |
| TC-19 | Overspeed alert | Phase 5 |
| TC-20 | Startup diagnostics | Phase 10 |
| TC-21 | Trip statistics | Phase 10 |
| TC-22 | Data logging | Phase 10 |
| TC-23 | Day/night modes | Phase 7 |
| TC-24 | Demo mode labelling | Phase 10 |
| TC-25 | End-to-end latency | Phase 11 |
| TC-26 | Boot time | Phase 11 |
| TC-27 | Endurance 2 hours | Phase 11 |

---

## 17. Key Design Constraints

1. **Single Pi owns everything** — no second controller, no cloud, no network at runtime.
2. **Backend is the single source of truth** — dashboard and phone are dumb consumers.
3. **Signal validity is mandatory** — every value must carry LIVE/SIMULATED/STALE/FAULT status; never display a stale value as live.
4. **Fault detection is hardware-driven** — broken wire → ADC code 0–39; short → 984–1023; software detects this, no extra hardware.
5. **All thresholds and constants in settings.yaml** — never hard-coded in source files.
6. **Offline-first** — Wi-Fi and Ethernet can be disabled; everything runs locally.
