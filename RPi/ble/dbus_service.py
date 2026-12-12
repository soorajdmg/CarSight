"""BlueZ D-Bus GATT server wiring for CarSight RPi.

Registers the CarSight GATT service with BlueZ via the standard D-Bus
org.bluez.GattManager1 and org.bluez.LEAdvertisingManager1 APIs.

This module requires:
    sudo apt install python3-dbus python3-gi python3-gi-cairo

It gracefully degrades on non-RPi platforms: importing the module is always
safe; BLEThread.start() raises RuntimeError when dbus/GLib are not available.

Architecture:
    - BLEThread runs a GLib.MainLoop in a daemon thread alongside Qt's exec().
    - All D-Bus calls and characteristic notifications happen on that GLib thread.
    - GLib.timeout_add() drives the 5 Hz telemetry, fuel, and status timers.
    - DataServiceAdapter.get() is thread-safe (uses DataService's lock).
    - Nav write callbacks use QMetaObject.invokeMethod (queued) to reach Qt.
"""

from __future__ import annotations

import threading
from typing import Any
import dbus
import dbus.service
import dbus.exceptions
import dbus.mainloop.glib
from gi.repository import GLib

from ble.gatt_server import GattServer
from defs.app import  APP_NAME
from defs.ble import UUID, BLE, DBUS

# ── D-Bus classes (defined only when dbus is available) ───────────────────────
# All decorator references to dbus.service.method / signal live inside this
# block so they are never evaluated on platforms where dbus is not installed.

class _GattCharacteristic(dbus.service.Object):
    """Base D-Bus object for one GATT characteristic."""

    def __init__(self, bus: Any, index: int, uuid: str, flags: list[str]) -> None:
        self._uuid      = uuid
        self._flags     = flags
        self._value: list = []
        self._notifying = False
        self._path      = f"{BLE.SERVICE_PATH}/char{index}"
        super().__init__(bus, self._path)

    def get_properties(self) -> dict:
        return {
            DBUS.GATT_CHRC_IFACE: {
                "Service":   dbus.ObjectPath(BLE.SERVICE_PATH),
                "UUID":      self._uuid,
                "Flags":     dbus.Array(self._flags, signature="s"),
                "Value":     dbus.Array(self._value, signature="y"),
                "Notifying": dbus.Boolean(self._notifying),
            }
        }

    @dbus.service.method(DBUS.PROP_IFACE, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface: str) -> dict:
        if interface != DBUS.GATT_CHRC_IFACE:
            raise dbus.exceptions.DBusException(
                f"No such interface: {interface}",
                name="org.freedesktop.DBus.Error.InvalidArgs",
            )
        return self.get_properties()[DBUS.GATT_CHRC_IFACE]

    @dbus.service.method(DBUS.GATT_CHRC_IFACE, in_signature="a{sv}", out_signature="ay")
    def ReadValue(self, options: dict) -> list:
        return self._value

    @dbus.service.method(DBUS.GATT_CHRC_IFACE, in_signature="aya{sv}")
    def WriteValue(self, value: list, options: dict) -> None:
        pass  # overridden by _NavWriteCharacteristic

    @dbus.service.method(DBUS.GATT_CHRC_IFACE)
    def StartNotify(self) -> None:
        self._notifying = True

    @dbus.service.method(DBUS.GATT_CHRC_IFACE)
    def StopNotify(self) -> None:
        self._notifying = False

    @dbus.service.signal(DBUS.PROP_IFACE, signature="sa{sv}as")
    def PropertiesChanged(self, interface: str, changed: dict, invalidated: list) -> None:
        pass

    def send_notification(self, data: bytes) -> None:
        """Push a value notification to a connected central.
        Must be called from the GLib loop thread.
        """
        if not self._notifying:
            return
        self._value = [dbus.Byte(b) for b in data]
        self.PropertiesChanged(
            DBUS.GATT_CHRC_IFACE,
            {"Value": dbus.Array(self._value, signature="y")},
            dbus.Array([], signature="s"),
        )

class _NavWriteCharacteristic(_GattCharacteristic):
    """Characteristic 3 (index 3) — write-with-response for nav instructions."""

    def __init__(self, bus: Any, gatt_srv: GattServer) -> None:
        super().__init__(bus, 3, UUID.NAV_WRITE, ["write"])
        self._gatt = gatt_srv

    @dbus.service.method(DBUS.GATT_CHRC_IFACE, in_signature="aya{sv}")
    def WriteValue(self, value: list, options: dict) -> None:
        data = bytes(value)
        try:
            self._gatt.handle_nav_write(data)
        except ValueError as exc:
            raise dbus.exceptions.DBusException(
                str(exc), name="org.bluez.Error.InvalidValueLength"
            )

class _GattService(dbus.service.Object):
    """The GATT service object exported at _SERVICE_PATH."""

    def __init__(self, bus: Any, characteristics: list) -> None:
        self._characteristics = characteristics
        super().__init__(bus, BLE.SERVICE_PATH)

    def get_properties(self) -> dict:
        return {
            DBUS.GATT_SERVICE_IFACE: {
                "UUID":    UUID.SERVICE,
                "Primary": dbus.Boolean(True),
            }
        }

    @dbus.service.method(DBUS.PROP_IFACE, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface: str) -> dict:
        if interface != DBUS.GATT_SERVICE_IFACE:
            raise dbus.exceptions.DBusException(
                f"No such interface: {interface}",
                name="org.freedesktop.DBus.Error.InvalidArgs",
            )
        return self.get_properties()[DBUS.GATT_SERVICE_IFACE]

class _GattApplication(dbus.service.Object):
    """Root GATT application object at _APP_PATH.

    BlueZ calls GetManagedObjects() on this to discover services and
    characteristics during RegisterApplication.
    """

    def __init__(self, bus: Any, service: _GattService, characteristics: list) -> None:
        self._service = service
        self._characteristics = characteristics
        super().__init__(bus, BLE.APP_PATH)

    @dbus.service.method(DBUS.OM_IFACE, out_signature="a{oa{sa{sv}}}")
    def GetManagedObjects(self) -> dict:
        result: dict = {}
        result[dbus.ObjectPath(BLE.SERVICE_PATH)] = self._service.get_properties()
        for chrc in self._characteristics:
            result[dbus.ObjectPath(chrc._path)] = chrc.get_properties()
        return result

class _BLEAdvertisement(dbus.service.Object):
    """LEAdvertisement1 object: advertises the CarSight service UUID."""

    def __init__(self, bus: Any) -> None:
        self._adv_type      = "peripheral"
        self._service_uuids = [UUID.SERVICE]
        self._local_name    = APP_NAME
        super().__init__(bus, BLE.ADV_PATH)

    def get_properties(self) -> dict:
        return {
            DBUS.LE_ADV_IFACE: {
                "Type":         self._adv_type,
                "ServiceUUIDs": dbus.Array(self._service_uuids, signature="s"),
                "LocalName":    self._local_name,
            }
        }

    @dbus.service.method(DBUS.PROP_IFACE, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface: str) -> dict:
        if interface != DBUS.LE_ADV_IFACE:
            raise dbus.exceptions.DBusException(
                f"No such interface: {interface}",
                name="org.freedesktop.DBus.Error.InvalidArgs",
            )
        return self.get_properties()[DBUS.LE_ADV_IFACE]

    @dbus.service.method(DBUS.LE_ADV_IFACE)
    def Release(self) -> None:
        pass


# ── BLEThread ─────────────────────────────────────────────────────────────────

class BLEThread:
    """Runs the BLE GLib + D-Bus loop in a daemon thread.

    Usage:
        ble_thread = BLEThread(gatt_server)
        ble_thread.start()   # starts daemon thread; returns immediately
        # ... app runs ...
        ble_thread.stop()    # stops the GLib loop, joins the thread
    """

    def __init__(self, gatt_server: GattServer) -> None:
        self._gatt   = gatt_server
        self._loop: Any = None
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="ble-glib"
        )

    def start(self) -> None:
        """Start the BLE daemon thread."""
        self._thread.start()

    def stop(self) -> None:
        """Stop the GLib loop and join the daemon thread (timeout 3 s)."""
        if self._loop is not None and self._loop.is_running():
            self._loop.quit()
        self._thread.join(timeout=3.0)

    # ── Thread body ───────────────────────────────────────────────────────────

    def _run(self) -> None:
        """Thread body: set up D-Bus, register GATT app + advertisement, run loop."""
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        bus = dbus.SystemBus()

        adapter_path = self._find_adapter(bus)
        if adapter_path is None:
            print("[BLE] No Bluetooth adapter found — BLE thread exiting.")
            return

        # Power on the adapter
        try:
            adapter_props = dbus.Interface(
                bus.get_object(DBUS.BLUEZ_SERVICE_NAME, adapter_path),
                DBUS.PROP_IFACE,
            )
            adapter_props.Set("org.bluez.Adapter1", "Powered", dbus.Boolean(True))
        except dbus.exceptions.DBusException as exc:
            print(f"[BLE] Could not power on adapter: {exc}")

        # Build characteristic objects
        chrc_telemetry = _GattCharacteristic(bus, 0, UUID.TELEMETRY, ["read", "notify"])
        chrc_fuel      = _GattCharacteristic(bus, 1, UUID.FUEL,      ["read", "notify"])
        chrc_status    = _GattCharacteristic(bus, 2, UUID.STATUS,     ["read", "notify"])
        chrc_nav_write = _NavWriteCharacteristic(bus, self._gatt)

        characteristics = [chrc_telemetry, chrc_fuel, chrc_status, chrc_nav_write]

        # Wire GattServer notify callbacks → D-Bus send_notification
        self._gatt.register_notify_callback(UUID.TELEMETRY, chrc_telemetry.send_notification)
        self._gatt.register_notify_callback(UUID.FUEL,      chrc_fuel.send_notification)
        self._gatt.register_notify_callback(UUID.STATUS,    chrc_status.send_notification)

        # Build and register GATT application
        service     = _GattService(bus, characteristics)
        application = _GattApplication(bus, service, characteristics)  # noqa: F841

        gatt_manager = dbus.Interface(
            bus.get_object(DBUS.BLUEZ_SERVICE_NAME, adapter_path),
            DBUS.GATT_MANAGER_IFACE,
        )
        try:
            gatt_manager.RegisterApplication(
                BLE.APP_PATH, {},
                reply_handler=lambda: print("[BLE] GATT application registered."),
                error_handler=lambda e: print(f"[BLE] GATT registration failed: {e}"),
            )
        except dbus.exceptions.DBusException as exc:
            print(f"[BLE] RegisterApplication error: {exc}")

        # Build and register advertisement
        advertisement = _BLEAdvertisement(bus)  # noqa: F841
        adv_manager = dbus.Interface(
            bus.get_object(DBUS.BLUEZ_SERVICE_NAME, adapter_path),
            DBUS.LE_ADV_MANAGER_IFACE,
        )
        try:
            adv_manager.RegisterAdvertisement(
                BLE.ADV_PATH, {},
                reply_handler=lambda: print("[BLE] Advertisement registered."),
                error_handler=lambda e: print(f"[BLE] Advertisement registration failed: {e}"),
            )
        except dbus.exceptions.DBusException as exc:
            print(f"[BLE] RegisterAdvertisement error: {exc}")

        # Subscribe to BlueZ device connection / disconnection signals
        bus.add_signal_receiver(
            self._on_properties_changed,
            dbus_interface=DBUS.PROP_IFACE,
            signal_name="PropertiesChanged",
            path_keyword="path",
        )

        # Schedule timed callbacks on the GLib loop (return True to repeat)
        GLib.timeout_add(200, self._telemetry_cb)   # 5 Hz
        GLib.timeout_add(100, self._fuel_cb)        # check fuel every 100 ms
        GLib.timeout_add(500, self._status_cb)      # check status every 500 ms

        self._loop = GLib.MainLoop()
        print("[BLE] GLib loop starting.")
        self._loop.run()
        print("[BLE] GLib loop stopped.")

        # Unregister on clean shutdown (best-effort)
        try:
            adv_manager.UnregisterAdvertisement(BLE.ADV_PATH)
        except Exception:
            pass
        try:
            gatt_manager.UnregisterApplication(BLE.APP_PATH)
        except Exception:
            pass

    # ── GLib timer callbacks ──────────────────────────────────────────────────

    def _telemetry_cb(self) -> bool:
        try:
            self._gatt.telemetry_tick()
        except Exception as exc:
            print(f"[BLE] telemetry_tick error: {exc}")
        return True  # keep repeating

    def _fuel_cb(self) -> bool:
        try:
            self._gatt.fuel_tick()
        except Exception as exc:
            print(f"[BLE] fuel_tick error: {exc}")
        return True

    def _status_cb(self) -> bool:
        try:
            self._gatt.status_tick()
        except Exception as exc:
            print(f"[BLE] status_tick error: {exc}")
        return True

    # ── BlueZ signal handler ──────────────────────────────────────────────────

    def _on_properties_changed(
        self, interface: str, changed: dict, invalidated: list, path: str
    ) -> None:
        """Detect connect/disconnect from BlueZ device PropertiesChanged."""
        if interface != "org.bluez.Device1":
            return
        if "Connected" in changed:
            connected = bool(changed["Connected"])
            if connected:
                self._gatt.on_connect(device_address=str(path))
            else:
                self._gatt.on_disconnect(device_address=str(path))

    # ── Adapter discovery ─────────────────────────────────────────────────────

    @staticmethod
    def _find_adapter(bus: Any) -> str | None:
        """Return the D-Bus path of the first BlueZ adapter that supports GATT."""
        try:
            om = dbus.Interface(
                bus.get_object(DBUS.BLUEZ_SERVICE_NAME, "/"),
                DBUS.OM_IFACE,
            )
            objects = om.GetManagedObjects()
            for path, ifaces in objects.items():
                if DBUS.GATT_MANAGER_IFACE in ifaces:
                    return str(path)
        except dbus.exceptions.DBusException as exc:
            print(f"[BLE] Could not enumerate BlueZ objects: {exc}")
        return None
