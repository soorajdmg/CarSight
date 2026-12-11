from enum import Enum
from dataclasses import dataclass
from typing import Any

"""
Contains Datatypes, classes, enums shared across backend.

Bit overengineered for integrating 2 sensors.
But this architecture is flexible enough that one can easily add new sensors
"""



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

class SensID(str, Enum):
    """Enum representing UUID of sensors."""
    SPEEDOMETER = "fff0"
    RPM         = "fff1"
    FUEL        = "fff2"
    INDICATOR   = "fff3"
    NAVIGATION  = "fff4"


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

    id: SensID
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