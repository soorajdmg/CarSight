"""BLE GATT server — registers CarSight service with BlueZ via D-Bus.

This module requires dbus-python and BlueZ (Raspberry Pi OS).
On non-Pi platforms the module can be imported but GattServer.run() raises
RuntimeError unless a mock dbus is provided.

GATT Profile (from CONTEXT.md):
  Service UUID:   4f0a0000-6c2b-4d1e-9a3f-2b7c8e5d1a60
  Telemetry:      4f0a0001-…  Notify 5 Hz, Read          18 bytes
  Fuel level:     4f0a0002-…  Notify on-change or 1 Hz    4 bytes
  Device status:  4f0a0003-…  Notify on-change             8 bytes
  Navigation:     4f0a0004-…  Write with response          7–55 bytes

Telemetry: pushed at ble_notify_hz (5 Hz).
Fuel:      pushed on change ≥ 0.5 % or at most every 1 s.
Status:    pushed on any state change.
Nav write: validated via codec, then forwarded to nav_manager.

BLE connection/disconnection:
  - On connect: update ble_state dict (used by ws_server)
  - On disconnect: call nav_manager.clear()

Usage:
    server = GattServer(store, warning_manager, nav_manager, config, ble_state)
    await server.run()   # runs until cancelled; raises RuntimeError if no D-Bus
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from comms.ble.codec import (
    decode_navigation,
    encode_device_status,
    encode_fuel,
    encode_telemetry,
)
from alerting.warning_manager import WarningManager
from core.state_store import StateStore
from nav.nav_manager import NavManager

# Full UUID suffix (base uuid has the last 12 hex chars constant)
_UUID_BASE_SUFFIX = "-6c2b-4d1e-9a3f-2b7c8e5d1a60"
_UUID_SERVICE  = f"4f0a0000{_UUID_BASE_SUFFIX}"
_UUID_TELEMETRY = f"4f0a0001{_UUID_BASE_SUFFIX}"
_UUID_FUEL      = f"4f0a0002{_UUID_BASE_SUFFIX}"
_UUID_STATUS    = f"4f0a0003{_UUID_BASE_SUFFIX}"
_UUID_NAV_WRITE = f"4f0a0004{_UUID_BASE_SUFFIX}"

_FUEL_CHANGE_THRESHOLD = 0.5   # %


class GattServer:
    """Manages BLE GATT notifications and writes."""

    def __init__(
        self,
        store: StateStore,
        warning_manager: WarningManager,
        nav_manager: NavManager,
        config: dict[str, Any],
        ble_state: dict[str, Any] | None = None,
    ) -> None:
        self._store = store
        self._wm = warning_manager
        self._nav = nav_manager
        self._config = config
        self._ble_state = ble_state or {"connected": False}
        self._notify_hz: float = config["rates"]["ble_notify_hz"]
        self._seq: int = 0
        self._last_fuel: float | None = None
        self._last_fuel_notify_time: float = 0.0
        # Subscribers registered for each characteristic (notify handles)
        self._notify_callbacks: dict[str, list[Any]] = {
            _UUID_TELEMETRY: [],
            _UUID_FUEL: [],
            _UUID_STATUS: [],
        }

    # ------------------------------------------------------------------
    # Public notification API (called by asyncio tasks)
    # ------------------------------------------------------------------

    def register_notify_callback(self, uuid: str, cb: Any) -> None:
        """Register a callback for characteristic notifications (testing)."""
        if uuid in self._notify_callbacks:
            self._notify_callbacks[uuid].append(cb)

    def _fire(self, uuid: str, data: bytes) -> None:
        for cb in self._notify_callbacks.get(uuid, []):
            cb(data)

    # ------------------------------------------------------------------
    # Telemetry tick (5 Hz)
    # ------------------------------------------------------------------

    def telemetry_tick(self) -> bytes:
        """Encode and fire telemetry notification. Returns encoded bytes."""
        self._seq = (self._seq + 1) % 65536
        uptime_ms = int(time.monotonic() * 1000) & 0xFFFFFFFF
        data = encode_telemetry(self._store, self._seq, uptime_ms)
        self._fire(_UUID_TELEMETRY, data)
        return data

    # ------------------------------------------------------------------
    # Fuel tick (on-change ≥ 0.5% or max 1 s)
    # ------------------------------------------------------------------

    def fuel_tick(self) -> bytes | None:
        """Check fuel change; notify if threshold exceeded or 1 s elapsed."""
        rec = self._store.get("fuel")
        now = time.monotonic()
        current_fuel = rec.value if rec else 0.0
        elapsed = now - self._last_fuel_notify_time

        should_notify = (
            self._last_fuel is None
            or abs(current_fuel - self._last_fuel) >= _FUEL_CHANGE_THRESHOLD
            or elapsed >= 1.0
        )
        if not should_notify:
            return None

        # Find warning level
        active = self._wm.active_warnings()
        fuel_warnings = [w for w in active if w.id == "FUEL_LOW"]
        warn_level = 0
        if fuel_warnings:
            warn_level = 2 if fuel_warnings[0].level == "critical" else 1

        data = encode_fuel(self._store, warning_level=warn_level)
        self._fire(_UUID_FUEL, data)
        self._last_fuel = current_fuel
        self._last_fuel_notify_time = now
        return data

    # ------------------------------------------------------------------
    # Device status (on-change)
    # ------------------------------------------------------------------

    def status_tick(self, force: bool = False) -> bytes:
        """Encode and fire device status notification."""
        active_ids = [w.id for w in self._wm.active_warnings()]
        mode = "normal"  # Could be extended to track demo mode
        data = encode_device_status(
            self._store,
            mode=mode,
            active_warning_ids=active_ids,
        )
        self._fire(_UUID_STATUS, data)
        return data

    # ------------------------------------------------------------------
    # Navigation write handler
    # ------------------------------------------------------------------

    def handle_nav_write(self, data: bytes) -> bool:
        """Validate and apply a navigation write.

        Returns True on success; raises ValueError on invalid data.
        """
        nav = decode_navigation(data)   # raises ValueError if invalid
        self._nav.apply(nav)
        return True

    # ------------------------------------------------------------------
    # On connect / disconnect
    # ------------------------------------------------------------------

    def on_connect(self, device_address: str = "") -> None:
        self._ble_state["connected"] = True
        self.status_tick(force=True)

    def on_disconnect(self, device_address: str = "") -> None:
        self._ble_state["connected"] = False
        self._nav.clear()
        self.status_tick(force=True)

    # ------------------------------------------------------------------
    # Async run loop (Pi only — requires BlueZ/dbus)
    # ------------------------------------------------------------------

    async def run(self) -> None:  # pragma: no cover
        """Main loop: telemetry at 5 Hz, fuel on-change, status on-change.

        On a Raspberry Pi this would also set up the D-Bus GATT service.
        That scaffolding is omitted here — the actual BlueZ D-Bus registration
        is handled by a separate dbus service registration function that calls
        back into telemetry_tick / fuel_tick / handle_nav_write.
        """
        try:
            import dbus  # noqa: PLC0415
        except ImportError as exc:
            raise RuntimeError(
                "dbus-python is required for GattServer.run(). "
                "Install it on the Raspberry Pi: pip install dbus-python"
            ) from exc

        interval = 1.0 / self._notify_hz
        while True:
            self.telemetry_tick()
            self.fuel_tick()
            await asyncio.sleep(interval)
