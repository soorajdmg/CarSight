from PySide6.QtCore import QTimer, Slot
from PySide6.QtWidgets import QGridLayout, QWidget

from defs.app import FontDB
from defs.sensor import SensorStatus
from data_service import DataService
from .gauge import GaugeWidget

class Dashboard(QWidget):
    """Displays sensor snapshots from the data service in a grid."""

    def __init__(
            self,
            data_service: DataService,
            fonts: FontDB,
            ui_refresh_time: int = 100,
            columns: int = 2,
            parent=None
        ) -> None:
        super().__init__(parent)
        self.data_service = data_service
        self.columns = max(1, columns)
        self._gauges: dict[str, GaugeWidget] = {}
        
        self.fonts: FontDB = fonts

        self.grid = QGridLayout(self)
        self._build_gauges()

        self._timer = QTimer(self)
        self._timer.setInterval(ui_refresh_time)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _build_gauges(self) -> None:

        ## large gauges
        db = self.data_service.dash_items
        sm = db.speedometer.spec
        speedometer_gauge = GaugeWidget(
            sensor_id=sm.id,
            name=sm.name,
            unit=sm.unit,
            min_val=sm.min,
            max_val=sm.max,
            parent=self,
            dial_font=self.fonts.dial_numeric_font
        )
        self._gauges.update({sm.id: speedometer_gauge})

        fl = db.fuel.spec
        fuel_gauge = GaugeWidget(
            sensor_id=fl.id,
            name=fl.name,
            unit=fl.unit,
            min_val=fl.min,
            max_val=fl.max,
            parent=self,
            dial_font=self.fonts.dial_numeric_font
        )
        self._gauges.update({fl.id: fuel_gauge})

        ## side gauges

        ## nav bar

        ## indicators

        self.grid.addWidget(speedometer_gauge, 1, 1)
        self.grid.addWidget(fuel_gauge, 1, 2)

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