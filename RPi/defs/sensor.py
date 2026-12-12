from enum import Enum
from dataclasses import dataclass
from defs.ble import UUID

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
