"""GattServer — notification scheduling and nav write handling.

This module contains only encode/schedule logic.  It has no D-Bus code.
The D-Bus layer (dbus_service.py) calls the tick methods on a timer and
wires characteristic send_notification callbacks via register_notify_callback.

Notification rates:
    Telemetry   — 5 Hz (every 200 ms), called by BLEThread timer
    Fuel Level  — on change ≥ 0.5 L (spec value) or at least every 1 s
    Device Status — polled every 500 ms; only fires when active warning set changes

GATT UUIDs:
    Service:    4f0a0000-6c2b-4d1e-9a3f-2b7c8e5d1a60
    Telemetry:  4f0a0001-…
    Fuel:       4f0a0002-…
    Status:     4f0a0003-…
    Nav Write:  4f0a0004-…
"""

from __future__ import annotations

import time
from typing import Any, Callable

from ble.codec import (
    decode_navigation,
    encode_device_status,
    encode_fuel,
    encode_telemetry,
)

_UUID_SUFFIX = "-6c2b-4d1e-9a3f-2b7c8e5d1a60"

UUID_SERVICE   = f"4f0a0000{_UUID_SUFFIX}"
UUID_TELEMETRY = f"4f0a0001{_UUID_SUFFIX}"
UUID_FUEL      = f"4f0a0002{_UUID_SUFFIX}"
UUID_STATUS    = f"4f0a0003{_UUID_SUFFIX}"
UUID_NAV_WRITE = f"4f0a0004{_UUID_SUFFIX}"

_FUEL_CHANGE_THRESHOLD = 0.5    # L — notify if fuel changes by this much
_FUEL_MAX_INTERVAL     = 1.0    # s  — notify at least this often regardless


class GattServer:
    """Manages BLE GATT notification scheduling and nav write dispatch.

    Decoupled from D-Bus: encode and fire logic lives here.
    dbus_service.BLEThread registers notify callbacks, then calls the
    tick methods on GLib timers.
    """

    def __init__(
        self,
        store: Any,
        warning_manager: Any,
        nav_manager: Any,
        notify_hz: float = 5.0,
    ) -> None:
        """
        Args:
            store: DataServiceAdapter (or any object with .get(name) / .snapshot())
            warning_manager: WarningManagerStub (or compatible)
            nav_manager: NavManagerStub (or compatible)
            notify_hz: telemetry notification frequency (default 5.0)
        """
        self._store = store
        self._wm = warning_manager
        self._nav = nav_manager
        self._notify_hz = notify_hz

        self._seq: int = 0
        self._last_fuel: float = 0.0
        self._last_fuel_notify_time: float = 0.0
        self._last_warning_ids: frozenset[str] = frozenset()
        self._connected: bool = False

        self._notify_callbacks: dict[str, list[Callable[[bytes], None]]] = {
            UUID_TELEMETRY: [],
            UUID_FUEL: [],
            UUID_STATUS: [],
        }

    # ── Callback registration ─────────────────────────────────────────────────

    def register_notify_callback(self, uuid: str, cb: Callable[[bytes], None]) -> None:
        """Register a function called with (data: bytes) when a characteristic fires.
        Called by dbus_service.py to wire D-Bus PropertiesChanged signals.
        """
        self._notify_callbacks.setdefault(uuid, []).append(cb)

    def _fire(self, uuid: str, data: bytes) -> None:
        for cb in self._notify_callbacks.get(uuid, []):
            cb(data)

    # ── Tick methods (called by BLEThread GLib timers) ────────────────────────

    def telemetry_tick(self) -> bytes:
        """Encode and fire a telemetry notification.

        Called every 200 ms (5 Hz) by the GLib timer in dbus_service.py.
        Returns the encoded bytes.
        """
        self._seq = (self._seq + 1) & 0xFFFF
        uptime_ms = int(time.monotonic() * 1000) & 0xFFFFFFFF
        data = encode_telemetry(self._store, self._seq, uptime_ms)
        self._fire(UUID_TELEMETRY, data)
        return data

    def fuel_tick(self) -> bool:
        """Check fuel level; fire notification if threshold exceeded or interval elapsed.

        Called every 100 ms by the GLib timer.
        Returns True if a notification was sent.
        """
        rec = self._store.get("fuel")
        now = time.monotonic()
        current_fuel = rec.value if rec is not None else 0.0
        elapsed = now - self._last_fuel_notify_time

        should_notify = (
            abs(current_fuel - self._last_fuel) >= _FUEL_CHANGE_THRESHOLD
            or elapsed >= _FUEL_MAX_INTERVAL
        )
        if not should_notify:
            return False

        active = self._wm.active_warnings()
        fuel_warnings = [w for w in active if getattr(w, "id", "").startswith("FUEL")]
        if any(getattr(w, "level", "") == "critical" for w in fuel_warnings):
            warn_level = 2
        elif fuel_warnings:
            warn_level = 1
        else:
            warn_level = 0

        data = encode_fuel(self._store, warning_level=warn_level)
        self._fire(UUID_FUEL, data)
        self._last_fuel = current_fuel
        self._last_fuel_notify_time = now
        return True

    def status_tick(self, force: bool = False) -> None:
        """Encode and fire a device status notification if warnings changed or forced.

        Called every 500 ms by the GLib timer, and immediately on connect/disconnect.
        """
        active = self._wm.active_warnings()
        current_ids = frozenset(getattr(w, "id", "") for w in active)

        if not force and current_ids == self._last_warning_ids:
            return

        self._last_warning_ids = current_ids
        data = encode_device_status(
            self._store,
            mode="normal",
            diag_bits=0,
            backend_version=1,
            active_warning_ids=list(current_ids),
        )
        self._fire(UUID_STATUS, data)

    # ── Nav write ─────────────────────────────────────────────────────────────

    def handle_nav_write(self, data: bytes) -> None:
        """Validate and dispatch a Nav Write characteristic payload.

        Args:
            data: raw bytes from the BLE write

        Raises:
            ValueError: if the payload is malformed (D-Bus layer converts to error)
        """
        nav = decode_navigation(data)
        self._nav.apply(nav)

    # ── Connection events ─────────────────────────────────────────────────────

    def on_connect(self, device_address: str = "") -> None:
        """Called when Android connects. Pushes an immediate status notification."""
        self._connected = True
        self.status_tick(force=True)

    def on_disconnect(self, device_address: str = "") -> None:
        """Called when Android disconnects. Clears nav state and pushes status."""
        self._connected = False
        self._nav.clear()
        self.status_tick(force=True)
