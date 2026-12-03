"""BLE binary codec — encode/decode all GATT characteristic payloads.

All formats are little-endian per CONTEXT.md § BLE Binary Formats.

Functions:
  encode_telemetry(state, seq, uptime_ms) -> bytes   — 18 bytes
  encode_fuel(state) -> bytes                        — 4 bytes
  encode_device_status(state, mode, diag_bits, version) -> bytes  — 8 bytes
  decode_navigation(data: bytes) -> NavInstruction   — raises ValueError on invalid

NavInstruction namedtuple:
  version, manoeuvre, distance_m, street_name
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from typing import Any

from core.state_store import StateStore

# ── Status codes ─────────────────────────────────────────────────────────────

_STATUS_CODE: dict[str, int] = {
    "LIVE": 0,
    "SIMULATED": 1,
    "STALE": 2,
    "FAULT": 3,
    "DEMO": 1,   # treat DEMO same as SIMULATED on wire
}

# ── Warning bitmask IDs ───────────────────────────────────────────────────────

_WARNING_BITS: dict[str, int] = {
    "FUEL_LOW":     1 << 0,
    "BATT_LOW":     1 << 1,
    "BATT_HIGH":    1 << 2,
    "TEMP_HIGH":    1 << 3,
    "OVERSPEED":    1 << 4,
    "SENSOR_FAULT": 1 << 5,
}

# ── NavInstruction ────────────────────────────────────────────────────────────

@dataclass
class NavInstruction:
    version: int
    manoeuvre: int      # 0–8 per spec
    distance_m: int     # metres
    street_name: str    # UTF-8, 0–48 bytes


# ── Telemetry — 18 bytes ─────────────────────────────────────────────────────
# Offset  Type    Field
#  0      uint8   format version = 1
#  1      uint8   validity flags: bit0=speed, 1=rpm, 2=temp, 3=battery, 4=fuel; bit5=demo
#  2      uint16  sequence number
#  4      uint16  speed × 0.1 km/h
#  6      uint16  RPM
#  8      int16   engine temp × 0.1 °C
# 10      uint16  battery mV
# 12      uint16  fuel × 0.1 %
# 14      uint32  Pi uptime ms

_TELEMETRY_FMT = "<BBHHHhHHI"
_TELEMETRY_SIZE = struct.calcsize(_TELEMETRY_FMT)   # should be 18


def encode_telemetry(
    store: StateStore,
    seq: int,
    uptime_ms: int | None = None,
) -> bytes:
    """Encode the 18-byte telemetry characteristic."""
    if uptime_ms is None:
        uptime_ms = int(time.monotonic() * 1000) & 0xFFFFFFFF

    snapshot = store.snapshot()

    def _get(name: str) -> Any:
        r = snapshot.get(name)
        return r if r else None

    speed_rec = _get("speed")
    rpm_rec   = _get("rpm")
    temp_rec  = _get("engine_temp")
    batt_rec  = _get("battery")
    fuel_rec  = _get("fuel")

    is_demo = any(
        r and r.status == "DEMO"
        for r in [speed_rec, rpm_rec, temp_rec, batt_rec, fuel_rec]
    )

    def valid(rec: Any) -> bool:
        return rec is not None and rec.status not in ("STALE", "FAULT")

    validity: int = 0
    if valid(speed_rec): validity |= 1 << 0
    if valid(rpm_rec):   validity |= 1 << 1
    if valid(temp_rec):  validity |= 1 << 2
    if valid(batt_rec):  validity |= 1 << 3
    if valid(fuel_rec):  validity |= 1 << 4
    if is_demo:          validity |= 1 << 5

    speed_raw = int((speed_rec.value if valid(speed_rec) else 0.0) * 10) & 0xFFFF
    rpm_raw   = int(rpm_rec.value   if valid(rpm_rec)   else 0.0) & 0xFFFF
    temp_raw  = int((temp_rec.value  if valid(temp_rec)  else 0.0) * 10)
    # int16 range check
    temp_raw  = max(-32768, min(32767, temp_raw))
    batt_raw  = int((batt_rec.value  if valid(batt_rec)  else 0.0) * 1000) & 0xFFFF
    fuel_raw  = int((fuel_rec.value  if valid(fuel_rec)  else 0.0) * 10) & 0xFFFF

    return struct.pack(
        _TELEMETRY_FMT,
        1,            # format version
        validity,
        seq & 0xFFFF,
        speed_raw,
        rpm_raw,
        temp_raw,
        batt_raw,
        fuel_raw,
        uptime_ms & 0xFFFFFFFF,
    )


# ── Fuel Level — 4 bytes ─────────────────────────────────────────────────────
# Offset  Type    Field
#  0      uint16  fuel × 0.1 %
#  2      uint8   status code 0=LIVE, 1=SIMULATED, 2=STALE, 3=FAULT
#  3      uint8   warning level 0=none, 1=warning, 2=critical

_FUEL_FMT = "<HBB"


def encode_fuel(store: StateStore, warning_level: int = 0) -> bytes:
    """Encode the 4-byte fuel level characteristic."""
    rec = store.get("fuel")
    fuel_val = rec.value if rec and rec.status not in ("STALE", "FAULT") else 0.0
    status_code = _STATUS_CODE.get(rec.status if rec else "STALE", 2)
    fuel_raw = int(fuel_val * 10) & 0xFFFF
    return struct.pack(_FUEL_FMT, fuel_raw, status_code, warning_level & 0xFF)


# ── Device Status — 8 bytes ──────────────────────────────────────────────────
# Offset  Type    Field
#  0      uint8   format version = 1
#  1      uint8   mode 0=normal, 1=demo
#  2      uint8   sensor health bit0=fuel OK, bit1=battery OK
#  3      uint8   diagnostics result bit per subsystem pass
#  4      uint16  active warnings bitmask
#  6      uint16  backend version

_STATUS_FMT = "<BBBBHH"


def encode_device_status(
    store: StateStore,
    mode: str = "normal",
    diag_bits: int = 0xFF,
    backend_version: int = 1,
    active_warning_ids: list[str] | None = None,
) -> bytes:
    """Encode the 8-byte device status characteristic."""
    fuel_rec = store.get("fuel")
    batt_rec = store.get("battery")

    sensor_health: int = 0
    if fuel_rec and fuel_rec.status not in ("FAULT", "STALE"):
        sensor_health |= 1 << 0
    if batt_rec and batt_rec.status not in ("FAULT", "STALE"):
        sensor_health |= 1 << 1

    warn_mask: int = 0
    for wid in (active_warning_ids or []):
        warn_mask |= _WARNING_BITS.get(wid, 0)

    mode_byte = 1 if mode == "demo" else 0

    return struct.pack(
        _STATUS_FMT,
        1,                          # format version
        mode_byte,
        sensor_health,
        diag_bits & 0xFF,
        warn_mask & 0xFFFF,
        backend_version & 0xFFFF,
    )


# ── Navigation Write — 7 to 55 bytes ─────────────────────────────────────────
# Offset  Type    Field
#  0      uint8   format version = 1
#  1      uint8   manoeuvre 0–8
#  2      uint32  distance metres
#  6      uint8   street name length n (0–48)
#  7      n bytes street name UTF-8

_MAX_STREET_BYTES = 48
_MAX_DISTANCE_M = 1_000_000
_VALID_MANOEUVRES = set(range(9))   # 0–8

_NAV_HEADER_FMT = "<BBIB"
_NAV_HEADER_SIZE = struct.calcsize(_NAV_HEADER_FMT)   # 7


def decode_navigation(data: bytes) -> NavInstruction:
    """Decode a navigation write payload.

    Raises ValueError with a descriptive message on any validation failure.
    """
    if len(data) < _NAV_HEADER_SIZE:
        raise ValueError(
            f"Navigation packet too short: {len(data)} bytes (minimum {_NAV_HEADER_SIZE})"
        )

    version, manoeuvre, distance_m, name_len = struct.unpack_from(_NAV_HEADER_FMT, data, 0)

    if version != 1:
        raise ValueError(f"Unsupported format version: {version} (expected 1)")

    if manoeuvre not in _VALID_MANOEUVRES:
        raise ValueError(f"Invalid manoeuvre code: {manoeuvre} (valid 0–8)")

    if distance_m > _MAX_DISTANCE_M:
        raise ValueError(f"Distance {distance_m} exceeds maximum {_MAX_DISTANCE_M} m")

    expected_total = _NAV_HEADER_SIZE + name_len
    if len(data) != expected_total:
        raise ValueError(
            f"Length mismatch: name_len={name_len} but packet has "
            f"{len(data) - _NAV_HEADER_SIZE} bytes of name data"
        )

    if name_len > _MAX_STREET_BYTES:
        raise ValueError(f"Street name too long: {name_len} bytes (max {_MAX_STREET_BYTES})")

    raw_name = data[_NAV_HEADER_SIZE : _NAV_HEADER_SIZE + name_len]
    try:
        street_name = raw_name.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Street name is not valid UTF-8: {exc}") from exc

    return NavInstruction(
        version=version,
        manoeuvre=manoeuvre,
        distance_m=distance_m,
        street_name=street_name,
    )


def encode_navigation(
    manoeuvre: int,
    distance_m: int,
    street_name: str,
) -> bytes:
    """Encode a navigation write payload (for use by the Flutter app / tests)."""
    name_bytes = street_name.encode("utf-8")
    if len(name_bytes) > _MAX_STREET_BYTES:
        raise ValueError(f"Street name too long: {len(name_bytes)} bytes (max {_MAX_STREET_BYTES})")
    if manoeuvre not in _VALID_MANOEUVRES:
        raise ValueError(f"Invalid manoeuvre code: {manoeuvre}")
    return struct.pack(_NAV_HEADER_FMT, 1, manoeuvre, distance_m, len(name_bytes)) + name_bytes
