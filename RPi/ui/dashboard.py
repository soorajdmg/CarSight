from typing import Callable
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from defs import FontDB, SensorStatus, UUID
from data_service import DataService
from log import *
from .gauge import GaugeWidget

class Dashboard(QWidget):
    """Displays sensor snapshots from the data service in a grid."""

    _closeRequested = Signal()
    """signals the app for closure request"""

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
        self._gauges: dict[UUID, GaugeWidget] = {}
        self._nav_label = QLabel(self)
        self._connection_label = QLabel(self)
        self._turn_label = QLabel(self)
        
        self.fonts: FontDB = fonts

        self.grid = QGridLayout(self)
        self._build_gauges()
        
        self._allow_close = False

        self.setStyleSheet("background-color: #11151d;")
        self.showFullScreen()
        self._timer = QTimer(self)
        self._timer.setInterval(ui_refresh_time)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _build_gauges(self) -> None:

        ## large gauges
        db = self.data_service.board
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

        self.grid.addWidget(self._connection_label, 0, 0, 1, 2)
        self.grid.addWidget(speedometer_gauge, 1, 0)
        self.grid.addWidget(fuel_gauge, 1, 1)

        card_style = """
            QLabel {
                background-color: #11151d;
                color: #e5e7eb;
                border: 1px solid #2c3342;
                border-radius: 10px;
                padding: 12px;
                font-size: 16px;
                font-weight: 600;
            }
        """
        for label in (self._nav_label, self._connection_label, self._turn_label):
            label.setMinimumHeight(64)
            label.setStyleSheet(card_style)
            label.setWordWrap(True)

        self._nav_label.setText("NAVIGATION\nNo instruction")
        self._connection_label.setText("PHONE DISCONNECTED")
        self._turn_label.setText("TURN INDICATOR\nOFF")

        self.grid.addWidget(self._nav_label, 2, 0, 1, 2)
        self.grid.addWidget(self._turn_label, 3, 0, 1, 2)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)

    def refresh(self) -> None:
        snapshot = self.data_service.get_data_snapshot()
        for sensor_id, gauge in self._gauges.items():
            reading = snapshot.get(sensor_id)
            if reading is None:
                continue
            ok = getattr(reading, "status", SensorStatus.OK) == SensorStatus.OK
            gauge.set_value(reading.value, ok=ok)

        # Navigation instruction received from the phone over the NAV_WRITE GATT characteristic.
        nav_record = snapshot.get(UUID.NAV_WRITE)
        if nav_record is not None and getattr(nav_record, "value", None) is not None:
            maneuver = nav_record.value
            maneuver_name = maneuver.type.value.replace("_", " ").upper()
            if maneuver.type.value == "clear":
                nav_text = "NAVIGATION\nNo active instruction"
            else:
                nav_text = f"NAVIGATION\n{maneuver_name}  •  {maneuver.dist:.0f} {maneuver.dist_unit}"
            self._nav_label.setText(nav_text)

        # Connection status and friendly device name are owned by DataService.
        connection_record = snapshot.get(UUID.STATUS)
        name_record = snapshot.get(UUID.DEVICE_NAME)
        connected = bool(connection_record.value) if connection_record is not None else False
        device_name = str(name_record.value).strip() if name_record is not None else ""
        if connected:
            display_name = device_name or "Unknown device"
            connection_text = f"CONNECTED  •  {display_name}"
        else:
            connection_text = "PHONE DISCONNECTED"
        self._connection_label.setText(connection_text)
        self._connection_label.setStyleSheet(
            "QLabel { background-color: #11151d; color: "
            + ("#22c55e" if connected else "#f87171")
            + "; border: 1px solid #2c3342; border-radius: 10px; padding: 12px; font-size: 18px; font-weight: 600; }"
        )

        turn_record = snapshot.get(UUID.TURN_INDICATOR)
        try:
            if turn_record is None or turn_record.status != SensorStatus.OK:
                turn_value = 0
            else:
                turn_value = int(round(float(turn_record.value)))
        except (TypeError, ValueError, OverflowError):
            turn_value = 0
        turn_text = {-1: "LEFT  ←", 0: "OFF", 1: "RIGHT  →"}.get(turn_value, "UNKNOWN")
        self._turn_label.setText(f"TURN INDICATOR\n{turn_text}")
        turn_color = "#facc15" if turn_value else "#9ca3af"
        self._turn_label.setStyleSheet(
            "QLabel { background-color: #11151d; color: " + turn_color
            + "; border: 1px solid #2c3342; border-radius: 10px; padding: 12px; font-size: 16px; font-weight: 600; }"
        )

    def show(self) -> None:
        info("Showing Dashboard", __name__)
        super().show()

    def attach_close_evt(self, evt: Callable):
        self._closeRequested.connect(evt)

    def closeEvent(self, event):
        if self._allow_close:
            event.accept()
        else:
            event.ignore()
            self._closeRequested.emit()

    def allow_close(self):
        self._allow_close = True