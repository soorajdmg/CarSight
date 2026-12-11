from enum import Enum
from dataclasses import dataclass

try:
    from adafruit_ads1x15 import ads1x15
    _PIN_A0 = ads1x15.Pin.A0
    _PIN_A1 = ads1x15.Pin.A1
except (ImportError, NotImplementedError):
    _PIN_A0 = 0
    _PIN_A1 = 1

"""
Contains all definitions shared across sensor module.

Bit overengineered for integrating 2 sensors.
But this architecture is flexible enough that one can easily
add new sensors on the go by editing the `SENSORS` list
"""

class SensorStatus(str, Enum):
    """Enum representing possible values of status of sensor."""
    OK                  = "ok"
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

    id: str
    name: str
    unit: str
    min: float
    max: float
    pin: int

@dataclass(frozen=True)
class SensorReading:
    """
    A single sensor reading (immutable)
    
    Attributes:
        sensor_id: ID of source sensor
        value: value of reading
        timestamp_ns: measurement time
        status: specifies validity of measurement
    """
    sensor_id: str
    value: float
    timestamp_ns: int
    status: SensorStatus = SensorStatus.OK


SENSORS: list[SensorSpec] = [
    SensorSpec(id="fff0", name="Speedometer", unit="km/h", min=0, max=200, pin=_PIN_A0),
    SensorSpec(id="fff1", name="Fuel Level" , unit="L"   , min=0, max=10 , pin=_PIN_A1)
]
"""List of all Sensors"""