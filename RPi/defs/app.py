from enum import Enum
from dataclasses import dataclass
from typing import Any

"""
Contains Datatypes, classes, enums shared across backend.

Bit overengineered for integrating 2 sensors.
But this architecture is flexible enough that one can easily add new sensors
"""

APP_NAME = "CarSight"
@dataclass
class FontDB:
    dial_numeric_font: str