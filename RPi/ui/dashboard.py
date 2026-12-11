from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QGridLayout, QWidget

from .gauge import GaugeWidget
from data_service import DataService
from sensor.definitions import SensorStatus

class Dashboard(QWidget):
    """Displays sensor snapshots from the data service in a grid."""

    def __init__(
            self,
            data_svc: DataService,
            ui_refresh_time: int = 100,
            columns: int = 2,
            fonts=dict(),
            parent=None
        ) -> None:
        super().__init__(parent)
        self.data_service = data_svc
        self.columns = max(1, columns)
        self._gauges: dict[str, GaugeWidget] = {}
        
        self.fonts = fonts

        self.grid = QGridLayout(self)
        self._build_gauges()

        self._timer = QTimer(self)
        self._timer.setInterval(ui_refresh_time)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _build_gauges(self) -> None:
        for idx, s in enumerate(self.data_service.sensor_list):
            gauge = GaugeWidget(
                sensor_id=str(s.spec.id),
                name=s.spec.name,
                unit=s.spec.unit,
                min_val=s.spec.min,
                max_val=s.spec.max,
                parent=self,
                fonts=self.fonts
            )
            row = idx // self.columns
            col = idx % self.columns
            self.grid.addWidget(gauge, row, col)
            self._gauges[str(s.spec.id)] = gauge

    def refresh(self) -> None:
        snapshot = self.data_service.get_sensor_snapshot()
        for sensor_id, gauge in self._gauges.items():
            reading = snapshot.get(sensor_id)
            if reading is None:
                continue
            ok = getattr(reading, "status", SensorStatus.OK) == SensorStatus.OK
            gauge.set_value(reading.value, ok=ok)