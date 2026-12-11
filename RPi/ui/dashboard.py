from PySide6.QtCore import QTimer, Slot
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
            parent=None
        ) -> None:
        super().__init__(parent)
        self.data_service = data_svc
        self.columns = max(1, columns)
        self._gauges: dict[str, GaugeWidget] = {}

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

    # ── BLE nav slots (invoked from AppUI via QMetaObject.invokeMethod) ───────

    @Slot()
    def _on_nav_received(self) -> None:
        """Called when Android sends a navigation instruction over BLE.
        Extend this slot to display turn-by-turn instructions on the dashboard.
        """
        pass

    @Slot()
    def _on_nav_cleared(self) -> None:
        """Called when the BLE central disconnects (nav state cleared).
        Extend this slot to hide any navigation overlay on the dashboard.
        """
        pass