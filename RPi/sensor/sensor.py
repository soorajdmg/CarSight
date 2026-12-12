from time import time_ns
from adafruit_ads1x15 import AnalogIn, ads1x15

from .mock import MockADC
from defs.record import NumericRecord
from defs.sensor import SensorSpec, SensorStatus, UUID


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


class FaultySensor(Sensor):
    """For handling all nasty cases like failed to detect sensor, etc"""
    def __init__(self, spec: SensorSpec) -> None:
        super().__init__(spec, MockADC(pin=-1, min= spec.min, max=spec.max))



SENS_SPECS: dict[UUID, SensorSpec] = {
    UUID.SPEEDOMETER: SensorSpec(UUID.SPEEDOMETER, "Speedometer", "km/h", 0, 180, ads1x15.Pin.A0),
    UUID.FUEL       : SensorSpec(UUID.FUEL       , "Fuel Level" , "L"   , 0, 10 , ads1x15.Pin.A1),
}
"""List of spec of all Sensors"""


"""List of all Sensors"""

SENSOR_SPEEDOMETER = Sensor(
    SENS_SPECS[UUID.SPEEDOMETER],
    MockADC(SENS_SPECS[UUID.SPEEDOMETER].pin,
        SENS_SPECS[UUID.SPEEDOMETER].min,
        SENS_SPECS[UUID.SPEEDOMETER].max,
        error_prob=0
    )
)
SENSOR_FUEL = Sensor(
    SENS_SPECS[UUID.FUEL],
    MockADC(SENS_SPECS[UUID.FUEL].pin,
        SENS_SPECS[UUID.FUEL].min,
        SENS_SPECS[UUID.FUEL].max,
        error_prob=0
    )
)