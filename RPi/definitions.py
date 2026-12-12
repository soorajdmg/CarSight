from enum import Enum
from dataclasses import dataclass
from typing import Any

"""
Contains Datatypes, classes, enums shared across backend.

Bit overengineered for integrating 2 sensors.
But this architecture is flexible enough that one can easily add new sensors
"""

APP_NAME = "CarSight"

########################################################
######################### BLE ##########################
########################################################


class THRESHOLDS:
    BLE_FUEL_CHANGE_THRESHOLD = 0.1    # L - notify if fuel changes by this much
    BLE_FUEL_MAX_INTERVAL     = 1.0    # s - notify at least this often regardless

_UUID_SUFFIX = "-6c2b-4d1e-9a3f-2b7c8e5d1a60"
class UUID(str, Enum):
    """Enum representing UUID of All things."""
    SERVICE        = f"4f0a0000{_UUID_SUFFIX}"
    TELEMETRY      = f"4f0a0001{_UUID_SUFFIX}"

    FUEL           = f"4f0a0010{_UUID_SUFFIX}"
    STATUS         = f"4f0a0011{_UUID_SUFFIX}"
    SPEEDOMETER    = f"4f0a0012{_UUID_SUFFIX}"
    TURN_INDICATOR = f"4f0a0013{_UUID_SUFFIX}"
    
    NAV_WRITE      = f"4f0a0020{_UUID_SUFFIX}"
class DBUS:
    BLUEZ_SERVICE_NAME   = "org.bluez"
    GATT_MANAGER_IFACE   = "org.bluez.GattManager1"
    LE_ADV_MANAGER_IFACE = "org.bluez.LEAdvertisingManager1"
    OM_IFACE        = "org.freedesktop.DBus.ObjectManager"
    PROP_IFACE      = "org.freedesktop.DBus.Properties"
    GATT_SERVICE_IFACE   = "org.bluez.GattService1"
    GATT_CHRC_IFACE      = "org.bluez.GattCharacteristic1"
    LE_ADV_IFACE         = "org.bluez.LEAdvertisement1"

class BLE:
    APP_PATH     = "/com/carsight"
    SERVICE_PATH = "/com/carsight/service0"
    ADV_PATH     = "/com/carsight/advertisement0"


########################################################
####################### Sensors ########################
########################################################

class SensorStatus(str, Enum):
    """Enum representing possible values of status of sensor."""
    OK                  = "ok"
    OUTDATED            = "outdated"
    VALUE_OUT_OF_BOUNDS = "value_out_of_bounds"
    VALUE_CORRUPTED     = "value_corrupted"
    SENSOR_FAILED       = "sensor_failed"


@dataclass(frozen=True)
class SensorSpec:
    """Specification of sensor (immutable)

    Attributes:
        id: Unique ID for sensor used across project.
        name: Name of sensor shown in the UI.
        unit: Measurement unit (such as 'km/h' or 'L').
        min: Minimum measurement value.
        max: Maximum measurement value.
        pin: ADC channel or pin number connected to this sensor.
    """

    id: UUID
    name: str
    unit: str
    min: float
    max: float
    pin: int



########################################################
###################### Readings ########################
########################################################

@dataclass(frozen=True)
class Reading:
    """
    A single sensor reading (immutable)
    
    Attributes:
        sensor_id: ID of source sensor
        value: value of reading
        timestamp_ns: measurement time
        status: specifies validity of measurement
    """
    sensor_id: str
    value: Any
    timestamp_ns: int
    status: SensorStatus = SensorStatus.OK


@dataclass(frozen=True)
class NumericReading(Reading):
    """
    A single numeric reading (immutable)
    """
    value: float


class Maneuver(str, Enum):
  CLEAR = "clear"
  STRAIGHT = "straight"
  LEFT = "left"
  RIGHT = "right"
  SLIGHTLEFT = "slight_left"
  SLIGHTRIGHT = "slight_right"
  UTURN = "uturn"
  ROUNDABOUT = "roundabout"
  ARRIVE = "arrive"


@dataclass(frozen=True)
class NavReading(Reading):
    """
    A single navigation data (immutable)
    """
    value: Maneuver

@dataclass
class FontDB:
    dial_numeric_font: str