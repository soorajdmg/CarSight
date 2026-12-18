from time import time_ns, monotonic

import board
import busio
import adafruit_ads1x15.ads1115 as ADS
from adafruit_ads1x15 import AnalogIn, ads1x15

from .mock import MockADC
from defs import NumericRecord, SensorSpec, SensorStatus, UUID

i2c = busio.I2C(board.SCL, board.SDA)
ads = ADS.ADS1115(i2c)

class Sensor:
    """encapsulates senosr specification and its attached source"""
    def __init__(self, spec: SensorSpec, source: AnalogIn | MockADC) -> None:
        self.spec = spec
        self.source = source

    def read(self) -> NumericRecord:
        now = time_ns()
        status = SensorStatus.OK
        value = float("nan")
        try:
            value = float(self.source.value)
            if value > self.spec.max or value < self.spec.min:
                status = SensorStatus.VALUE_OUT_OF_BOUNDS
            else:
                status = SensorStatus.OK
        except Exception:
            status = SensorStatus.SENSOR_FAILED

        return NumericRecord(
            sensor_id=self.spec.id,
            value=value,
            timestamp_ns=now,
            status=status,
        )


SENS_SPECS: dict[UUID, SensorSpec] = {
    UUID.SPEEDOMETER   : SensorSpec(UUID.SPEEDOMETER   , "Speedometer"   , "km/h" , 0 , 180, ads1x15.Pin.A0),
    UUID.FUEL          : SensorSpec(UUID.FUEL          , "Fuel Level"    , "L"    , 0 , 10 , ads1x15.Pin.A1),
    UUID.TURN_INDICATOR: SensorSpec(UUID.TURN_INDICATOR, "Turn Indicator", "state", -1, 1  , ads1x15.Pin.A2),
    UUID.ENGINE        : SensorSpec(UUID.ENGINE        , "Engine"        , "RPM"  , 0 , 10000, ads1x15.Pin.A3),
}
"""List of spec of all Sensors"""


"""List of all Sensors"""
# SENSOR_SPEEDOMETER = Sensor(
#     SENS_SPECS[UUID.SPEEDOMETER],
#     MockADC(SENS_SPECS[UUID.SPEEDOMETER].pin,
#         SENS_SPECS[UUID.SPEEDOMETER].min,
#         SENS_SPECS[UUID.SPEEDOMETER].max,
#         error_prob=0
#     )
# )

# SENSOR_FUEL = Sensor(
#     SENS_SPECS[UUID.FUEL],
#     MockADC(SENS_SPECS[UUID.FUEL].pin,
#         SENS_SPECS[UUID.FUEL].min,
#         SENS_SPECS[UUID.FUEL].max,
#         error_prob=0
#     )
# )
SENSOR_SPEEDOMETER = Sensor(
    SENS_SPECS[UUID.SPEEDOMETER],
    AnalogIn(ads, SENS_SPECS[UUID.SPEEDOMETER].pin,
    )
)

SENSOR_FUEL = Sensor(
    SENS_SPECS[UUID.FUEL],
    AnalogIn(ads, SENS_SPECS[UUID.FUEL].pin,
    )
)

SENSOR_ENGINE = Sensor(
    SENS_SPECS[UUID.ENGINE],
    MockADC(SENS_SPECS[UUID.ENGINE].pin,
        SENS_SPECS[UUID.ENGINE].min,
        SENS_SPECS[UUID.ENGINE].max,
        error_prob=0,
        value_fx=lambda *_ : SENSOR_SPEEDOMETER.read().value / 
            SENSOR_SPEEDOMETER.spec.max * SENS_SPECS[UUID.ENGINE].max
    )
)


def _simulated_turn_indicator() -> int:
    """Repeat: left for 2 s, off for 4 s, right for 2 s, off for 4 s."""
    phase = monotonic() % 12.0
    if phase < 2.0:
        return -1
    if phase < 6.0:
        return 0
    if phase < 8.0:
        return 1
    return 0


SENSOR_TURN_INDICATOR = Sensor(
    SENS_SPECS[UUID.TURN_INDICATOR],
    MockADC(
        SENS_SPECS[UUID.TURN_INDICATOR].pin,
        SENS_SPECS[UUID.TURN_INDICATOR].min,
        SENS_SPECS[UUID.TURN_INDICATOR].max,
        error_prob=0,
        value_fx=_simulated_turn_indicator,
    ),
)
