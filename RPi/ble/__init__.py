"""BLE GATT package for CarSight RPi.

Public surface:
    BLEThread       — starts/stops the BlueZ D-Bus GLib loop in a daemon thread
    GattServer      — notification scheduling logic (codec + adapter agnostic)
    DataServiceAdapter — bridges DataService to the codec store interface
    WarningManagerStub — always returns no active warnings
    NavManagerStub     — fires callbacks on nav write / clear
"""

from ble.dbus_service import BLEThread
from ble.gatt_server import GattServer
from ble.adapter import DataServiceAdapter
from ble.stubs import WarningManagerStub, NavManagerStub

__all__ = [
    "BLEThread",
    "GattServer",
    "DataServiceAdapter",
    "WarningManagerStub",
    "NavManagerStub",
]
