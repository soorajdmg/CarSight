import threading

from time import time_ns
from typing import Optional
from sensor.sensor import Sensor, SENSOR_SPEEDOMETER, SENSOR_FUEL, SENSOR_TURN_INDICATOR, SENSOR_ENGINE, HW_AVAILABLE
from defs import Record, Maneuver, ManeuverType, NavRecord, SensorStatus, UUID
from log import *

class DashboardItems:
    speedometer: Sensor
    fuel: Sensor
    turnIndicator: Sensor
    navigation: Maneuver

    """contains all data structures associated with things in dashboard"""

    def __init__(self) -> None:
        """Initializes dashboard items"""
        self.speedometer = SENSOR_SPEEDOMETER
        self.fuel = SENSOR_FUEL
        self.engine = SENSOR_ENGINE
        self.turnIndicator = SENSOR_TURN_INDICATOR
        self.navigation = Maneuver(
            type=ManeuverType.CLEAR, dist=0.0, dist_unit="m", timestamp_ns=time_ns()
        )
        info("Initialized dashboard items", __name__)
        
    def get_sensor_readings(self) -> list[Record]:
        """returns sensor reading for all sensors"""
        readings: list[Record] = [
            self.speedometer.read(),
            self.fuel.read(),
            self.engine.read(),
            self.turnIndicator.read(),
        ]

        return readings
    def get_sensor_list(self) -> list:
        """Returns list of all sensors currently being polled"""
        return [
            self.speedometer,
            self.fuel,
            self.engine,
            self.turnIndicator,
            self.navigation
        ]


class DataService:
    """
    This is a service class that act as data mediator between sensors,
    diaplay and BLE for data access. The service constantly communicates
    with ADC, fetches data and stores it in the local storage, and returns
    data whenever requested
    """
    def __init__(self,  board: DashboardItems, poll_interval: float = 0.1) -> None:
        """
        Args:
            board (SensorBoard): board: attached SensorBoard
            poll_interval (float, optional): interval at which sensor values are measured.
                Defaults to 0.1s
        """
        self.board = board
        self.poll_interval = poll_interval
        self._lock = threading.Lock()
        self._store: dict[UUID, Record] = {
            UUID.STATUS: Record(
                sensor_id=UUID.STATUS,
                value=False,
                timestamp_ns=time_ns(),
                status=SensorStatus.OK,
            ),
            UUID.NAV_WRITE: NavRecord(
                sensor_id=UUID.NAV_WRITE,
                value=board.navigation,
                timestamp_ns=board.navigation.timestamp_ns,
                status=SensorStatus.OK,
            ),
            UUID.DEVICE_NAME: Record(
                sensor_id=UUID.DEVICE_NAME,
                value="",
                timestamp_ns=time_ns(),
                status=SensorStatus.OK,
            ),
        }
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._poll_loop, name="DataService-Poller", daemon=False)
        info("initialized Data Services", __name__)


    def start(self):
        """starts the thread which polls value from sensor"""
        info("Starting data service", __name__)
        self._thread.start()

    def stop(self):
        """stops polling thread"""
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join()

        info("Data service stopped", __name__)

    def _poll_loop(self):
        info("Polling Sensors", __name__, "DataService@_poll_loop")
        while not self._stop_event.is_set():
            readings = self.board.get_sensor_readings()
            with self._lock:
                for item in readings:
                    self._store[item.sensor_id] = item
            self._stop_event.wait(self.poll_interval)

    def get_data_snapshot(self) -> dict[UUID, Record]:
        """Returns all current sensor readings"""
        with self._lock:
            return dict(self._store)

    def update_navigation(self, maneuver: ManeuverType, dist_m: float) -> None:
        """Store the latest navigation instruction received over BLE."""
        now = time_ns()
        record = NavRecord(
            sensor_id=UUID.NAV_WRITE,
            value=Maneuver(
                type=maneuver,
                dist=float(dist_m),
                dist_unit="m",
            ),
            timestamp_ns=now,
            status=SensorStatus.OK,
        )
        with self._lock:
            self._store[UUID.NAV_WRITE] = record

    def set_connected_device(self, connected: bool, device_name: Optional[str] = None) -> None:
        """Update BLE connection state and the friendly name of the active device.

        BLE-specific discovery stays in BLEServer; this service owns the
        application state consumed by the UI. Both values are updated under
        one lock so readers cannot observe mismatched connection/name state.
        """
        now = time_ns()
        name = (device_name or "").strip() if connected else ""
        with self._lock:
            self._store[UUID.STATUS] = Record(
                sensor_id=UUID.STATUS,
                value=bool(connected),
                timestamp_ns=now,
                status=SensorStatus.OK,
            )
            self._store[UUID.DEVICE_NAME] = Record(
                sensor_id=UUID.DEVICE_NAME,
                value=name,
                timestamp_ns=now,
                status=SensorStatus.OK,
            )

    def set_device_connected(self, connected: bool) -> None:
        """Backward-compatible status-only update."""
        current = self.get_data_snapshot().get(UUID.DEVICE_NAME)
        name = current.value if current is not None else ""
        self.set_connected_device(connected, name if connected else None)

    @property
    def sensor_list(self) -> list:
        """Returns list of all sensors currently being polled"""
        return self.board.get_sensor_list()
