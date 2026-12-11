from time import time_ns

from .mock import MockADC

try:
    import board
    from adafruit_ads1x15 import AnalogIn, ADS1115
    _HW_AVAILABLE = True
except (ImportError, NotImplementedError):
    AnalogIn = None
    _HW_AVAILABLE = False
from .definitions import SensorSpec, SensorReading, SensorStatus, SENSORS


class Sensor:
    def __init__(self, spec: SensorSpec, adc_src: "AnalogIn | MockADC") -> None:
        self.spec = spec
        self.adc_src = adc_src

    def read(self) -> SensorReading:
        now = time_ns()
        status = SensorStatus.OK
        value = float("nan")
        try:
            value = float(self.adc_src.value)
            if value > self.spec.max or value < self.spec.min:
                status = SensorStatus.VALUE_OUT_OF_BOUNDS
            else:
                status = SensorStatus.OK
        except Exception:
            status = SensorStatus.SENSOR_FAILED

        return SensorReading(
            sensor_id=self.spec.id,
            value=value,
            timestamp_ns=now,
            status=status,
        )


class SensorBoard:
    """Holds all sensors together in one place.

    Attributes:
        sensors: List of all sensors
    """

    def __init__(self, is_mock: bool, mock_error_prob: float = 0) -> None:
        """Initializes sensor board

        Args:
            is_mock (bool): if true, it inits all sensors with dummy sensors.
                If false, it initializes with actual sensor definitions
            mock_error_prob (float): probability of returning error value if using mock
        """

        self._sensor_map: dict[str, SensorSpec] = dict()
        self.sensors: list[Sensor] = list()
        if is_mock:
            for s in SENSORS:
                self.sensors.append(
                    Sensor(s, MockADC(s.pin, s.min, s.max, error_prob=mock_error_prob))
                )
                self._sensor_map[s.id] = s

            self.is_working = True

        else:
            try:
                if not _HW_AVAILABLE:
                    raise RuntimeError("Hardware libraries not available on this platform")
                i2c = board.I2C()
                ads = ADS1115(i2c)
                for s in SENSORS:
                    self.sensors.append(Sensor(s, AnalogIn(ads, s.pin)))
                    self._sensor_map[s.id] = s

                self.is_working = True
            except:
                self.is_working = False
                print(f"{__name__}: Error while initializing")

    def get_readings(self) -> list[SensorReading]:
        """returns sensor reading for all sensors"""
        readings: list[SensorReading] = list()
        for sensor in self.sensors:
            reading = sensor.read()
            readings.append(reading)

        return readings

    def sensor_from_id(self, sensor_id: str) -> SensorSpec:
        """returns sensor spec corresponding to given sensor ID"""
        if sensor_id in self._sensor_map:
            return self._sensor_map[sensor_id]
        else:
            raise KeyError(f"sensor with ID {sensor_id} not found")

