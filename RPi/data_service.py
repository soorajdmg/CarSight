import threading

from sensor.definitions import SensorReading
from sensor.adc import SensorBoard, Sensor


class DataService:
    """
    This is a service class that act as data mediator between sensors,
    diaplay and BLE for data access. The service constantly communicates
    with ADC, fetches data and stores it in the local storage, and returns
    data whenever requested
    """
    def __init__(self,  board: SensorBoard, poll_interval: float = 0.1) -> None:
        """
        Args:
            board (SensorBoard): board: attached SensorBoard
            poll_interval (float, optional): interval at which sensor values are measured.
                Defaults to 0.1s
        """
        self.board = board
        self.poll_interval = poll_interval
        self._lock = threading.Lock()
        self._store: dict[str, SensorReading] = {}
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)

    def start(self):
        """starts the thread which polls value from sensor"""
        self._thread.start()

    def stop(self):
        """stops polling thread"""
        self._stop_event.set()
        self._thread.join(timeout=1.0)

    def _poll_loop(self):
        while not self._stop_event.is_set():
            readings = self.board.get_readings()
            with self._lock:
                for item in readings:
                    self._store[item.sensor_id] = item
            self._stop_event.wait(self.poll_interval)

    def get_sensor_snapshot(self) -> dict[str, SensorReading]:
        """Returns all current sensor readings"""
        with self._lock:
            return dict(self._store)

    @property
    def sensor_list(self) -> list[Sensor]:
        """Returns list of all sensors currently being polled"""
        return self.board.sensors