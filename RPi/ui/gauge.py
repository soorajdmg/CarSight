import math
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from definitions import SensID

class GaugeWidget(QWidget):
    """A gauge card."""

    def __init__(
            self,
            sensor_id: SensID,
            name: str,
            unit: str,
            min_val: float = 0,
            max_val: float = 100,
            start_angle: float = -135.0,
            end_angle: float = 135.0,
            parent=None,
            major_step=20,
            dial_font="",
            minor_divisions=1
        ) -> None:
        super().__init__(parent)
        self.sensor_id = sensor_id
        self.name = name
        self.unit = unit
        self.min_val = min_val
        self.max_val = max_val

        self.start_angle = start_angle
        self.end_angle = end_angle
        
        self.dial_font = dial_font

        self.major_step = min(max_val/2, major_step)
        self.minor_divisions = min(1, minor_divisions)
    
        self._target = min_val
        self._current = min_val
        self._ok = True
        self.setMinimumSize(220, 220)
    
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick_animation)
        self._timer.start()
        
    def set_value(self, value: float, ok: bool = True) -> None:
        self._ok = ok
        if not ok or math.isnan(value):
            self._target = self.min_val
            return
        self._target = max(self.min_val, min(self.max_val, float(value)))
    
    def _tick_animation(self) -> None:
            diff = self._target - self._current
            if abs(diff) > 0.05:
                self._current += diff * 0.22
                self.update()
            elif self._current != self._target:
                self._current = self._target
                self.update()
    
    def _value_to_angle_deg(self, val: float) -> float:
        # 0 km/h at bottom-left (-135 deg from top / 225 deg math), sweeping clockwise 270 deg
        span = max(1e-6, self.max_val - self.min_val)
        ratio = max(0.0, min(1.0, (val - self.min_val) / span))
        return self.start_angle + ratio * (self.end_angle - self.start_angle)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        size = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        radius = size * 0.44

        # Dial background and rim
        dial_rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        painter.setPen(QPen(QColor("#2c3342"), max(2.0, size * 0.015)))
        painter.setBrush(QColor("#11151d"))
        painter.drawEllipse(dial_rect)

        # Major and minor ticks
        total_steps = int(round((self.max_val - self.min_val) / self.major_step))
        total_minor = total_steps * self.minor_divisions

        for i in range(total_minor + 1):
            val = self.min_val + (i / max(1, total_minor)) * (self.max_val - self.min_val)
            # In Qt QPainter.rotate(deg), 0 deg is straight up (12 o'clock), clockwise positive
            angle_deg = self._value_to_angle_deg(val)
            rad = math.radians(angle_deg - 90.0)

            is_major = (i % self.minor_divisions) == 0
            outer_r = radius * 0.90
            inner_r = radius * (0.76 if is_major else 0.83)

            p1 = QPointF(cx + math.cos(rad) * inner_r, cy + math.sin(rad) * inner_r)
            p2 = QPointF(cx + math.cos(rad) * outer_r, cy + math.sin(rad) * outer_r)

            is_high = val >= self.max_val * 0.8
            pen_color = QColor("#ef4444") if (is_high and is_major) else (
                QColor("#e5e7eb") if is_major else QColor("#6b7280")
            )
            pen_w = max(2.2, size * 0.012) if is_major else max(1.2, size * 0.006)
            painter.setPen(QPen(pen_color, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(p1, p2)

            if is_major:
                label_r = radius * 0.62
                lx = cx + math.cos(rad) * label_r
                ly = cy + math.sin(rad) * label_r
                font = QFont(self.dial_font, int(max(5.0, size * 0.036)), QFont.Weight.Bold)
                painter.setFont(font)
                painter.setPen(QColor("#d1d5db"))
                label_rect = QRectF(lx - size * 0.09, ly - size * 0.06, size * 0.18, size * 0.12)
                painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, f"{int(round(val))}")

        # Needle
        needle_angle = self._value_to_angle_deg(self._current)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(needle_angle)

        needle_len = radius * 0.82
        tail_len = radius * 0.16
        half_base = max(3.0, size * 0.022)
        needle_poly = QPolygonF([
            QPointF(-half_base, tail_len),
            QPointF(0.0, -needle_len),
            QPointF(half_base, tail_len),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#f43f5e"))
        painter.drawPolygon(needle_poly)
        painter.restore()

        # Center cap
        cap_r = max(6.0, size * 0.045)
        painter.setBrush(QColor("#1f2937"))
        painter.setPen(QPen(QColor("#9ca3af"), max(1.5, size * 0.008)))
        painter.drawEllipse(QPointF(cx, cy), cap_r, cap_r)

        # Digital readout & unit
        val_str = "ERR" if not self._ok else f"{self._current:.0f}"
        val_font = QFont(self.dial_font)
        val_font.setPointSizeF(max(11.0, size * 0.09))
        painter.setFont(val_font)
        painter.setPen(QColor("#f9fafb") if self._ok else QColor("#ef4444"))
        readout_rect = QRectF(cx - radius * 0.45, cy + radius * 0.25, radius * 0.90, radius * 0.32)
        painter.drawText(readout_rect, Qt.AlignmentFlag.AlignCenter, val_str)

        unit_font = QFont(self.dial_font)
        unit_font.setPointSizeF(max(8.0, size * 0.042))
        painter.setFont(unit_font)
        painter.setPen(QColor("#9ca3af"))
        unit_rect = QRectF(cx - radius * 0.45, cy + radius * 0.52, radius * 0.90, radius * 0.22)
        painter.drawText(unit_rect, Qt.AlignmentFlag.AlignCenter, self.unit)