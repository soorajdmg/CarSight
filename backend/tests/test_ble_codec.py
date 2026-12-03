"""T-08-01 acceptance tests for BLE codec.

Covers:
  - encode_telemetry: correct size, field values, validity flags, demo flag
  - encode_fuel: correct size, values, status/warning codes
  - encode_device_status: correct size, sensor health, warning bitmask
  - decode_navigation: all 9 valid manoeuvre codes, street name UTF-8, error cases
  - encode_navigation + decode_navigation round-trip
"""

from __future__ import annotations

import struct
import time

import pytest

from comms.ble.codec import (
    NavInstruction,
    decode_navigation,
    encode_device_status,
    encode_fuel,
    encode_navigation,
    encode_telemetry,
    _TELEMETRY_SIZE,
)
from core.signal_record import SignalRecord
from core.state_store import StateStore


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _store_with(*recs: SignalRecord) -> StateStore:
    store = StateStore()
    for r in recs:
        store.update(r)
    return store


def _rec(name: str, value: float, status: str = "LIVE", source: str = "adc") -> SignalRecord:
    return SignalRecord(
        name=name, value=value, unit="", status=status,
        source=source, timestamp=time.monotonic(),
    )


# ---------------------------------------------------------------------------
# encode_telemetry
# ---------------------------------------------------------------------------

def test_telemetry_is_18_bytes() -> None:
    store = StateStore()
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    assert len(data) == 18
    assert _TELEMETRY_SIZE == 18


def test_telemetry_format_version_is_1() -> None:
    data = encode_telemetry(StateStore(), seq=1, uptime_ms=0)
    assert data[0] == 1


def test_telemetry_speed_encoded_correctly() -> None:
    store = _store_with(_rec("speed", 64.5, "SIMULATED", "sim"))
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    # Speed at offset 4, uint16, × 0.1
    speed_raw = struct.unpack_from("<H", data, 4)[0]
    assert speed_raw == 645   # 64.5 × 10


def test_telemetry_rpm_encoded_correctly() -> None:
    store = _store_with(_rec("rpm", 3200, "SIMULATED", "sim"))
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    rpm_raw = struct.unpack_from("<H", data, 6)[0]
    assert rpm_raw == 3200


def test_telemetry_temp_encoded_correctly() -> None:
    store = _store_with(_rec("engine_temp", 88.5, "SIMULATED", "sim"))
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    temp_raw = struct.unpack_from("<h", data, 8)[0]
    assert temp_raw == 885   # 88.5 × 10


def test_telemetry_battery_encoded_as_mv() -> None:
    store = _store_with(_rec("battery", 12.6))
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    batt_raw = struct.unpack_from("<H", data, 10)[0]
    assert batt_raw == 12600   # 12.6 V × 1000 = 12600 mV


def test_telemetry_fuel_encoded_correctly() -> None:
    store = _store_with(_rec("fuel", 50.0))
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    fuel_raw = struct.unpack_from("<H", data, 12)[0]
    assert fuel_raw == 500   # 50.0 × 10


def test_telemetry_validity_flags_set_for_live_signals() -> None:
    store = _store_with(
        _rec("speed", 60.0, "SIMULATED", "sim"),
        _rec("rpm",   3000, "SIMULATED", "sim"),
        _rec("engine_temp", 90.0, "SIMULATED", "sim"),
        _rec("battery", 12.6),
        _rec("fuel", 50.0),
    )
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    validity = data[1]
    assert validity & (1 << 0)  # speed valid
    assert validity & (1 << 1)  # rpm valid
    assert validity & (1 << 2)  # temp valid
    assert validity & (1 << 3)  # battery valid
    assert validity & (1 << 4)  # fuel valid


def test_telemetry_stale_signal_clears_validity_flag() -> None:
    store = _store_with(_rec("fuel", 0.0, "STALE"))
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    assert not (data[1] & (1 << 4))


def test_telemetry_demo_flag_set() -> None:
    store = _store_with(_rec("fuel", 50.0, "DEMO"))
    data = encode_telemetry(store, seq=1, uptime_ms=0)
    assert data[1] & (1 << 5)


def test_telemetry_seq_wraps_at_65535() -> None:
    store = StateStore()
    data = encode_telemetry(store, seq=65536, uptime_ms=0)
    seq_raw = struct.unpack_from("<H", data, 2)[0]
    assert seq_raw == 0  # 65536 & 0xFFFF = 0


# ---------------------------------------------------------------------------
# encode_fuel
# ---------------------------------------------------------------------------

def test_fuel_is_4_bytes() -> None:
    data = encode_fuel(StateStore())
    assert len(data) == 4


def test_fuel_value_encoded() -> None:
    store = _store_with(_rec("fuel", 42.0))
    data = encode_fuel(store)
    fuel_raw = struct.unpack_from("<H", data, 0)[0]
    assert fuel_raw == 420   # 42.0 × 10


def test_fuel_status_live_is_0() -> None:
    store = _store_with(_rec("fuel", 50.0, "LIVE"))
    data = encode_fuel(store)
    assert data[2] == 0


def test_fuel_status_stale_is_2() -> None:
    store = _store_with(_rec("fuel", 0.0, "STALE"))
    data = encode_fuel(store)
    assert data[2] == 2


def test_fuel_warning_level_encoded() -> None:
    store = _store_with(_rec("fuel", 10.0))
    data = encode_fuel(store, warning_level=1)
    assert data[3] == 1


# ---------------------------------------------------------------------------
# encode_device_status
# ---------------------------------------------------------------------------

def test_device_status_is_8_bytes() -> None:
    data = encode_device_status(StateStore())
    assert len(data) == 8


def test_device_status_format_version_is_1() -> None:
    data = encode_device_status(StateStore())
    assert data[0] == 1


def test_device_status_mode_normal_is_0() -> None:
    data = encode_device_status(StateStore(), mode="normal")
    assert data[1] == 0


def test_device_status_mode_demo_is_1() -> None:
    data = encode_device_status(StateStore(), mode="demo")
    assert data[1] == 1


def test_device_status_sensor_health_bits() -> None:
    store = _store_with(_rec("fuel", 50.0, "LIVE"), _rec("battery", 12.6, "LIVE"))
    data = encode_device_status(store)
    assert data[2] & (1 << 0)   # fuel OK
    assert data[2] & (1 << 1)   # battery OK


def test_device_status_fault_clears_health_bit() -> None:
    store = _store_with(_rec("fuel", 0.0, "FAULT"))
    data = encode_device_status(store)
    assert not (data[2] & (1 << 0))   # fuel NOT OK


def test_device_status_warning_bitmask() -> None:
    data = encode_device_status(StateStore(), active_warning_ids=["FUEL_LOW", "OVERSPEED"])
    warn_mask = struct.unpack_from("<H", data, 4)[0]
    assert warn_mask & (1 << 0)   # FUEL_LOW
    assert warn_mask & (1 << 4)   # OVERSPEED


# ---------------------------------------------------------------------------
# decode_navigation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("manoeuvre", range(9))
def test_decode_nav_all_valid_manoeuvres(manoeuvre: int) -> None:
    data = encode_navigation(manoeuvre, 500, "Test Street")
    nav = decode_navigation(data)
    assert nav.manoeuvre == manoeuvre
    assert nav.version == 1


def test_decode_nav_street_name_preserved() -> None:
    data = encode_navigation(2, 350, "MG Road")
    nav = decode_navigation(data)
    assert nav.street_name == "MG Road"
    assert nav.distance_m == 350


def test_decode_nav_empty_street_name() -> None:
    data = encode_navigation(0, 0, "")
    nav = decode_navigation(data)
    assert nav.street_name == ""


def test_decode_nav_unicode_street_name() -> None:
    data = encode_navigation(2, 100, "Champs-Élysées")
    nav = decode_navigation(data)
    assert nav.street_name == "Champs-Élysées"


def test_decode_nav_raises_on_wrong_version() -> None:
    # Manually craft packet with version=2
    import struct as st
    data = st.pack("<BBIB", 2, 1, 100, 0)
    with pytest.raises(ValueError, match="version"):
        decode_navigation(data)


def test_decode_nav_raises_on_invalid_manoeuvre() -> None:
    data = encode_navigation(2, 100, "Street")
    # Patch manoeuvre byte to 9
    bdata = bytearray(data)
    bdata[1] = 9
    with pytest.raises(ValueError, match="manoeuvre"):
        decode_navigation(bytes(bdata))


def test_decode_nav_raises_on_length_mismatch() -> None:
    data = encode_navigation(2, 100, "Street")
    # Truncate 2 bytes
    with pytest.raises(ValueError):
        decode_navigation(data[:-2])


def test_decode_nav_raises_on_invalid_utf8() -> None:
    # Craft a packet with invalid UTF-8 in name
    import struct as st
    name_bytes = b"\xff\xfe"   # invalid UTF-8
    data = st.pack("<BBIB", 1, 2, 100, len(name_bytes)) + name_bytes
    with pytest.raises(ValueError, match="UTF-8"):
        decode_navigation(data)


def test_decode_nav_raises_on_too_short() -> None:
    with pytest.raises(ValueError, match="short"):
        decode_navigation(b"\x01\x02")


# ---------------------------------------------------------------------------
# Round-trip encode → decode
# ---------------------------------------------------------------------------

def test_encode_decode_roundtrip() -> None:
    for mcode in range(9):
        encoded = encode_navigation(mcode, 1000, f"Street {mcode}")
        nav = decode_navigation(encoded)
        assert nav.manoeuvre == mcode
        assert nav.distance_m == 1000
        assert nav.street_name == f"Street {mcode}"
