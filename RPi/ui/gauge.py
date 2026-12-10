from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

class GaugeWidget(QWidget):
    """A gauge card."""

    def __init__(self, sensor_id: str, name: str, unit: str, min_val: float, max_val: float, parent=None) -> None:
        super().__init__(parent)
        self.sensor_id = sensor_id
        self.name = name
        self.unit = unit
        self.min_val = min_val
        self.max_val = max_val

        layout = QVBoxLayout(self)
        self.title_label = QLabel(self.name)
        self.value_label = QLabel(f"-- {self.unit}")
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: float, ok: bool = True) -> None:
        if not ok:
            self.value_label.setText(f"ERR {self.unit}")
            return
        self.value_label.setText(f"{value:.1f} {self.unit}")
