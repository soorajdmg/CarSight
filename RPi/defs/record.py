from typing import Any
from enum import Enum
from dataclasses import dataclass
from defs.sensor import SensorStatus
########################################################
###################### Readings ########################
########################################################

@dataclass(frozen=True)
class Record:
    """
    A single sensor record (immutable)
    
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
class NumericRecord(Record):
    """
    A single numeric record (immutable)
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
class NavRecord(Record):
    """
    A single navigation record (immutable)
    """
    value: Maneuver
