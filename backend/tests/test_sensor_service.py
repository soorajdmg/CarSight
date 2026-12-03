"""T-02-01 acceptance tests for SensorService.

Tests verify:
- Calibrated fuel % from known ADC codes
- Calibrated battery V from known ADC codes
- FAULT declared after 3 consecutive out-of-band readings
- FAULT clears on recovery (counter resets)
- Correct clamping at tolerance bands (40–84, 939–983)
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from hal.mock_adc import MockAdc
from sensors.sensor_service import SensorService, _calibrate, _ChannelState


# ---------------------------------------------------------------------------
# Minimal stub config (matches settings.yaml schema)
# ---------------------------------------------------------------------------
_CFG: dict[str, Any] = {
    "rates": {"adc_hz": 20},
    "calibration": {
        "fuel":    {"code_min": 85, "code_max": 938, "v_min": 0.0,  "v_max": 100.0},
        "battery": {"code_min": 85, "code_max": 938, "v_min": 9.0,  "v_max": 16.0},
    },
}


def _make_service(adc: MockAdc) -> tuple[SensorService, list[Any]]:
    """Return (service, published_records)."""
    published: list[Any] = []

    store = MagicMock()
    store.update.side_effect = published.append

    return SensorService(adc, store, _CFG), published


# ---------------------------------------------------------------------------
# _calibrate unit tests
# ---------------------------------------------------------------------------
def test_calibrate_fuel_min() -> None:
    cal = _CFG["calibration"]["fuel"]
    assert _calibrate(85, cal) == pytest.approx(0.0, abs=0.01)


def test_calibrate_fuel_max() -> None:
    cal = _CFG["calibration"]["fuel"]
    assert _calibrate(938, cal) == pytest.approx(100.0, abs=0.01)


def test_calibrate_fuel_midpoint() -> None:
    cal = _CFG["calibration"]["fuel"]
    # midpoint code ≈ (85+938)/2 = 511.5 → ~50%
    assert _calibrate(511.5, cal) == pytest.approx(50.0, abs=0.1)


def test_calibrate_battery_min() -> None:
    cal = _CFG["calibration"]["battery"]
    assert _calibrate(85, cal) == pytest.approx(9.0, abs=0.01)


def test_calibrate_battery_max() -> None:
    cal = _CFG["calibration"]["battery"]
    assert _calibrate(938, cal) == pytest.approx(16.0, abs=0.01)


def test_calibrate_clamps_below_code_min() -> None:
    cal = _CFG["calibration"]["fuel"]
    # Code 40 is in tolerance band → clamped to code_min (85) → 0 %
    assert _calibrate(40, cal) == pytest.approx(0.0, abs=0.01)


def test_calibrate_clamps_above_code_max() -> None:
    cal = _CFG["calibration"]["fuel"]
    # Code 983 → clamped to code_max (938) → 100 %
    assert _calibrate(983, cal) == pytest.approx(100.0, abs=0.01)


# ---------------------------------------------------------------------------
# _ChannelState: fault detection
# ---------------------------------------------------------------------------
def test_no_fault_on_normal_codes() -> None:
    ch = _ChannelState()
    for _ in range(10):
        _, status = ch.push(512)
    assert status == "LIVE"


def test_fault_declared_after_3_consecutive_low() -> None:
    ch = _ChannelState()
    ch.push(10)
    _, s1 = ch.push(10)
    assert s1 == "LIVE"   # only 2 consecutive
    _, s2 = ch.push(10)
    assert s2 == "FAULT"  # 3rd consecutive → FAULT


def test_fault_declared_after_3_consecutive_high() -> None:
    ch = _ChannelState()
    for _ in range(3):
        _, status = ch.push(1000)
    assert status == "FAULT"


def test_fault_counter_resets_on_normal_code() -> None:
    ch = _ChannelState()
    ch.push(10)
    ch.push(10)
    ch.push(512)   # normal → counter resets
    _, s = ch.push(10)
    assert s == "LIVE"   # only 1 consecutive after reset


def test_fault_clears_after_recovery() -> None:
    ch = _ChannelState()
    # Trigger fault
    for _ in range(3):
        ch.push(10)
    _, s_fault = ch.push(10)
    assert s_fault == "FAULT"
    # Recover
    _, s_live = ch.push(512)
    assert s_live == "LIVE"


# ---------------------------------------------------------------------------
# SensorService integration: tick → published record
# ---------------------------------------------------------------------------
def test_tick_publishes_fuel_record() -> None:
    adc = MockAdc({0: 511, 1: 511})
    svc, published = _make_service(adc)
    svc._tick()
    fuel_records = [r for r in published if r.name == "fuel"]
    assert len(fuel_records) >= 1
    rec = fuel_records[-1]
    assert rec.unit == "%"
    assert rec.source == "adc"
    assert rec.status == "LIVE"
    assert 0.0 <= rec.value <= 100.0


def test_tick_publishes_battery_record() -> None:
    adc = MockAdc({0: 511, 1: 511})
    svc, published = _make_service(adc)
    svc._tick()
    bat_records = [r for r in published if r.name == "battery"]
    assert len(bat_records) >= 1
    rec = bat_records[-1]
    assert rec.unit == "V"
    assert rec.status == "LIVE"
    assert 9.0 <= rec.value <= 16.0


def test_tick_fault_on_broken_wire() -> None:
    """Code 0 for 3+ consecutive ticks → FAULT."""
    adc = MockAdc({0: 0, 1: 511})
    svc, published = _make_service(adc)
    for _ in range(3):
        svc._tick()
    fuel_records = [r for r in published if r.name == "fuel"]
    last = fuel_records[-1]
    assert last.status == "FAULT"
    assert last.value == 0.0


def test_tick_fault_on_vcc_short() -> None:
    """Code 1023 for 3+ consecutive ticks → FAULT."""
    adc = MockAdc({0: 1023, 1: 511})
    svc, published = _make_service(adc)
    for _ in range(3):
        svc._tick()
    fuel_records = [r for r in published if r.name == "fuel"]
    assert fuel_records[-1].status == "FAULT"


def test_tick_known_fuel_value() -> None:
    """Code 511 → fuel ~49.9% (using calibration formula)."""
    adc = MockAdc({0: 511, 1: 511})
    svc, published = _make_service(adc)
    # Push enough ticks to fill filter windows (5 median + 4 MA = 5 ticks minimum)
    for _ in range(5):
        svc._tick()
    fuel_records = [r for r in published if r.name == "fuel"]
    last = fuel_records[-1]
    expected = (511 - 85) / (938 - 85) * 100.0
    assert last.value == pytest.approx(expected, abs=0.5)


def test_tick_known_battery_value() -> None:
    """Code 511 → battery ≈ 9 + (511-85)/(938-85)*7 V."""
    adc = MockAdc({0: 511, 1: 511})
    svc, published = _make_service(adc)
    for _ in range(5):
        svc._tick()
    bat_records = [r for r in published if r.name == "battery"]
    last = bat_records[-1]
    expected = 9.0 + (511 - 85) / (938 - 85) * 7.0
    assert last.value == pytest.approx(expected, abs=0.1)
