from time import time_ns, monotonic
from typing import Callable, Optional

from .mock import MockADC
from defs import NumericRecord, SensorSpec, SensorStatus, UUID
from log import *

try:
    import board
    from adafruit_ads1x15 import AnalogIn, ads1x15, ADS1115
    i2c = board.I2C()
    ads = ADS1115(i2c)
    HW_AVAILABLE = True
    _PIN = [ads1x15.Pin.A0, ads1x15.Pin.A1, ads1x15.Pin.A2, ads1x15.Pin.A3]
except Exception:
    HW_AVAILABLE = False
    AnalogIn = None
    ads1x15 = None
    _PIN = [0, 1, 2, 3]

class Sensor:
    """encapsulates senosr specification and its attached source"""
    def __init__(self, spec: SensorSpec, source, scalar: Optional[Callable[[float], float]] = None) -> None:
        self.spec = spec
        self.source = source
        if scalar is None:
            min = self.spec.min
            max = self.spec.max
            # from observation: 1V = 8000
            # measured sensor range is [11, 26400]
            self.scaler = lambda x: (x - 11) / (26400 - 11) * (max - min) + min
        else:
            self.scaler = scalar
    def read(self) -> NumericRecord:
        now = time_ns()
        status = SensorStatus.OK
        value = float("nan")
        try:
            info(self.source.value)
            value = self.scaler(self.source.value)
            if value > self.spec.max or value < self.spec.min:
                status = SensorStatus.VALUE_OUT_OF_BOUNDS
            else:
                status = SensorStatus.OK
        except Exception as E:
            exception(f"Sesnor read failed {E}")
            status = SensorStatus.SENSOR_FAILED

        return NumericRecord(
            sensor_id=self.spec.id,
            value=value,
            timestamp_ns=now,
            status=status,
        )


SENS_SPECS: dict[UUID, SensorSpec] = {
    UUID.SPEEDOMETER    : SensorSpec(UUID.SPEEDOMETER    , "Speedometer"      , "km/h" , 0 , 180  , _PIN[0]),
    UUID.FUEL           : SensorSpec(UUID.FUEL           , "Fuel Level"       , "L"    , 0 , 10   , _PIN[1]),
    UUID.TURN_INDICATORL: SensorSpec(UUID.TURN_INDICATORL, "Turn Indicator L" , "state", 0 , 1    , _PIN[2]),
    UUID.TURN_INDICATORR: SensorSpec(UUID.TURN_INDICATORR, "Turn Indicator R" , "state", 0 , 1    , _PIN[3]),
    UUID.TURN_INDICATOR : SensorSpec(UUID.TURN_INDICATOR , "Turn Indicator"   , "state", -1, 1    , -1),
    UUID.ENGINE         : SensorSpec(UUID.ENGINE         , "Engine"           , "RPM"  , 0 , 10000, -2),
}
"""List of spec of all Sensors"""



def _make_sensor(spec: SensorSpec, value_fx = None, use_mock=False):
    info(f"{HW_AVAILABLE}")
    if (not use_mock) and (HW_AVAILABLE and AnalogIn is not None):
        info(f"Making real sensor {spec}")
        return Sensor(spec, AnalogIn(ads, spec.pin))
    info(f"Making Mock sensor {spec}")
    return Sensor(
        spec,
        MockADC(spec.pin, spec.min, spec.max, error_prob=0, value_fx=value_fx),
        scalar=lambda x:x
    )

def composite_LR_reading() -> int:
    print(SENSOR_TURN_INDICATORL.read())
    print(SENSOR_TURN_INDICATORR.read())
    if SENSOR_TURN_INDICATORL.read().value > 0.5:
        return -1
    elif SENSOR_TURN_INDICATORR.read().value > 0.5:
        return 1
    else:
        return 0

def simulated_LR_readung() -> int:
    return -1

"""List of all Sensors"""
SENSOR_SPEEDOMETER = _make_sensor(SENS_SPECS[UUID.SPEEDOMETER])

SENSOR_FUEL = _make_sensor(SENS_SPECS[UUID.FUEL])
SENSOR_TURN_INDICATORR = _make_sensor(SENS_SPECS[UUID.TURN_INDICATORR])
SENSOR_TURN_INDICATORL = _make_sensor(SENS_SPECS[UUID.TURN_INDICATORL])
SENSOR_TURN_INDICATOR = _make_sensor(SENS_SPECS[UUID.TURN_INDICATOR], value_fx=composite_LR_reading, use_mock=True)

def sim_engine() -> float:
    return SENSOR_SPEEDOMETER.read().value / SENSOR_SPEEDOMETER.spec.max * SENS_SPECS[UUID.ENGINE].max    
SENSOR_ENGINE = _make_sensor(SENS_SPECS[UUID.ENGINE], value_fx=sim_engine, use_mock=True)