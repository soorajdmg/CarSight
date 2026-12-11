from time import time_ns
from adafruit_ads1x15 import AnalogIn, ads1x15

from .mock import MockADC
from definitions import SensorSpec, NumericReading, SensorStatus, SensID


class Sensor:
    """encapsulates senosr specification and its attached source"""
    def __init__(self, spec: SensorSpec, source: AnalogIn | MockADC) -> None:
        self.spec = spec
        self.source = source

    def read(self) -> NumericReading:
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

        return NumericReading(
            sensor_id=self.spec.id,
            value=value,
            timestamp_ns=now,
            status=status,
        )


class FaultySensor(Sensor):
    """For handling all nasty cases like failed to detect sensor, etc"""
    def __init__(self, spec: SensorSpec) -> None:
        super().__init__(spec, MockADC(pin=-1, min= spec.min, max=spec.max))



SENS_SPECS: dict[SensID, SensorSpec] = {
    SensID.SPEEDOMETER: SensorSpec(SensID.SPEEDOMETER, "Speedometer", "km/h", 0, 180, ads1x15.Pin.A0),
    SensID.FUEL       : SensorSpec(SensID.FUEL       , "Fuel Level" , "L"   , 0, 10 , ads1x15.Pin.A1),
}
"""List of spec of all Sensors"""


"""List of all Sensors"""

SENSOR_SPEEDOMETER = Sensor(
    SENS_SPECS[SensID.SPEEDOMETER],
    MockADC(SENS_SPECS[SensID.SPEEDOMETER].pin,
        SENS_SPECS[SensID.SPEEDOMETER].min,
        SENS_SPECS[SensID.SPEEDOMETER].max,
        error_prob=0
    )
)
SENSOR_FUEL = Sensor(
    SENS_SPECS[SensID.FUEL],
    MockADC(SENS_SPECS[SensID.FUEL].pin,
        SENS_SPECS[SensID.FUEL].min,
        SENS_SPECS[SensID.FUEL].max,
        error_prob=0
    )
)