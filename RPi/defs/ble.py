from enum import Enum

class THRESHOLDS:
    BLE_FUEL_CHANGE_THRESHOLD = 0.1    # L - notify if fuel changes by this much
    BLE_FUEL_MAX_INTERVAL     = 1.0    # s - notify at least this often regardless

_UUID_SUFFIX = "-6c2b-4d1e-9a3f-2b7c8e5d1a60"
class UUID(str, Enum):
    """Enum representing UUID of All things."""
    SERVICE        = f"4f0a0000{_UUID_SUFFIX}"
    TELEMETRY      = f"4f0a0001{_UUID_SUFFIX}"

    FUEL           = f"4f0a0100{_UUID_SUFFIX}"
    STATUS         = f"4f0a0101{_UUID_SUFFIX}"
    DEVICE_NAME    = f"4f0a0103{_UUID_SUFFIX}"
    SPEEDOMETER    = f"4f0a0102{_UUID_SUFFIX}"
    ENGINE         = f"4f0a0104{_UUID_SUFFIX}"
    TURN_INDICATOR = f"4f0a0110{_UUID_SUFFIX}"
    TURN_INDICATORL= f"4f0a0111{_UUID_SUFFIX}"
    TURN_INDICATORR= f"4f0a0112{_UUID_SUFFIX}"
    
    NAV_WRITE      = f"4f0a0200{_UUID_SUFFIX}"

class DBUS:
    BLUEZ_SERVICE     = "org.bluez"
    GATT_MANAGER_IF   = "org.bluez.GattManager1"
    LE_ADV_MANAGER_IF = "org.bluez.LEAdvertisingManager1"
    OM_IF             = "org.freedesktop.DBus.ObjectManager"
    PROP_IF           = "org.freedesktop.DBus.Properties"
    GATT_SERVICE_IF   = "org.bluez.GattService1"
    GATT_CHRC_IF      = "org.bluez.GattCharacteristic1"
    LE_ADV_IF         = "org.bluez.LEAdvertisement1"
    LE_DEV_IF         = "org.bluez.Device1"

class BLE:
    APP_PATH     = "/com/carsight"
    SERVICE_PATH = "/com/carsight/service0"
    ADV_PATH     = "/com/carsight/advertisement0"

DEFAULT_ADAPTER = "/org/bluez/hci0"

SENSOR_NAME = {
    UUID.FUEL: "fuel",
    UUID.SPEEDOMETER: "speedometer",
    UUID.ENGINE: "engine",
    UUID.TURN_INDICATOR: "turn_indicator",
}

BLUEZ_RULES = (
    "type='signal',sender='org.bluez',interface='org.freedesktop.DBus.Properties',member='PropertiesChanged'",
    "type='signal',sender='org.bluez',interface='org.freedesktop.DBus.ObjectManager',member='InterfacesRemoved'",
)