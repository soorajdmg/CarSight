from typing import Any
from enum import Enum
from dataclasses import dataclass
from .sensor import SensorStatus
from .ble import UUID

@dataclass(frozen=True)
class Record:
    """A single immutable data record."""
    sensor_id: UUID
    value: Any
    timestamp_ns: int
    status: SensorStatus


@dataclass(frozen=True)
class NumericRecord(Record):
    value: float


class ManeuverType(str, Enum):
    CLEAR = "clear"
    STRAIGHT = "straight"
    LEFT = "left"
    RIGHT = "right"
    SLIGHTLEFT = "slightLeft"
    SLIGHTRIGHT = "slightRight"
    UTURN = "uTurn"
    ROUNDABOUT = "roundabout"
    ARRIVE = "arrive"

MANEUVER_MAP: dict[str, ManeuverType] = {
    "clear": ManeuverType.CLEAR,
    "straight": ManeuverType.STRAIGHT,
    "left": ManeuverType.LEFT,
    "right": ManeuverType.RIGHT,
    "slightLeft": ManeuverType.SLIGHTLEFT,
    "slightRight": ManeuverType.SLIGHTRIGHT,
    "uTurn": ManeuverType.UTURN,
    "roundabout": ManeuverType.ROUNDABOUT,
    "arrive": ManeuverType.ARRIVE,
}

@dataclass(frozen=True)
class Maneuver:
    type: ManeuverType
    dist: float
    dist_unit: str
    timestamp_ns: int = 0
    status: SensorStatus = SensorStatus.OK


@dataclass(frozen=True)
class NavRecord(Record):
    value: Maneuver
