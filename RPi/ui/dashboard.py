import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QWidget

from defs import APP_NAME, FontDB, SensorStatus, UUID
from data_service import DataService
from log import *
from .gauge import GaugeWidget

# ── Fixed canvas (RPi 7" display) ─────────────────────────────────────────────
_W = 800
_H = 480
_BG = "#0b0d12"

# ── Layout constants ──────────────────────────────────────────────────────────
_CONN_H  = 26

# Large gauges — 320 px so they dominate the 480 px tall screen
_LARGE_D = 320
_LARGE_R = _LARGE_D // 2    # 160

# Fuel gauge — slightly larger, shifted downward
_SMALL_D = 160
_SMALL_R = _SMALL_D // 2    # 80

# Gauge centres:
#   Large gauges overlap each other by ~20 px at centre:
#     RIGHT_CX - LEFT_CX = 2*_LARGE_R - 20 = 300
#     LEFT_CX = 250, RIGHT_CX = 550
#   Their rims cross at x=410 (left inner edge) and x=390 (right inner edge),
#   which is fully behind the fuel gauge (fuel spans x=335..465).
_LARGE_CY = 215
_LEFT_CX  = 250
_RIGHT_CX = 550

_FUEL_CX  = _W // 2         # 400 — horizontally centred
# Fuel shifted down so its bottom sits partially behind the nav panel.
# Nav top = 338, fuel bottom = FUEL_CY + 65.
# For ~17 px hidden: FUEL_CY = 338 - 65 + 17 = 290
_FUEL_CY  = 265

# Navigation panel — 55 % wide, top overlaps gauge & fuel bottoms
_NAV_W   = 360
_NAV_H   = 110
_NAV_Y   = 310
_NAV_X   = (_W - _NAV_W) // 2   # 220


# ── Arrow polygon helper ───────────────────────────────────────────────────────

def _arrow_polygon(cx: float, cy: float, size: float, direction: int) -> QPolygonF:
    """
    Build a solid white navigation-arrow polygon centred at (cx, cy).
      direction  0 → straight up
                -1 → turn left
                +1 → turn right
    `size` is the full height/width budget for the shape.
    """
    s  = size / 2.0
    sw = s * 0.16        # half-width of shafts
    hw = s * 0.44        # arrowhead half-width (wing span from centre to tip)
    hh = s * 0.38        # arrowhead depth

    if direction == 0:
        # Straight upward arrow — 7 vertices, clockwise from bottom-left
        tip_y  = cy - s
        base_y = cy + s
        neck_y = tip_y + hh
        return QPolygonF([
            QPointF(cx - sw, base_y),
            QPointF(cx - sw, neck_y),
            QPointF(cx - hw, neck_y),
            QPointF(cx,      tip_y),
            QPointF(cx + hw, neck_y),
            QPointF(cx + sw, neck_y),
            QPointF(cx + sw, base_y),
        ])

    # ── Turn arrow ────────────────────────────────────────────────────────────
    # Layout: vertical shaft (cx ± sw) from base_y up to top_y.
    # At arm_y the shaft sprouts a horizontal arm in `sign` direction.
    # The arrowhead sits at the end of the horizontal arm.
    sign = 1.0 if direction == 1 else -1.0

    top_y  = cy - s                 # top of vertical shaft
    base_y = cy + s * 0.55          # bottom of vertical shaft
    arm_y  = cy - s * 0.12          # centreline of horizontal arm

    # Horizontal arm extents
    arm_start_x = cx + sign * sw    # arm exits from the inner face of the shaft
    arm_end_x   = cx + sign * s     # arrowhead tip x
    neck_x      = arm_end_x - sign * hh   # base of arrowhead (back face)

    h_top = arm_y - sw              # top edge of horizontal arm
    h_bot = arm_y + sw              # bottom edge of horizontal arm

    # 12-vertex clockwise polygon:
    # Start at bottom-left, trace outer contour, close at start.
    # For a RIGHT turn (sign=+1):
    #   outer = left side, inner = right side of vertical shaft
    # We work direction-independently by writing left=cx-sw, right=cx+sw
    # and flipping the arm side based on sign.

    # For the shaft top cap: the shaft continues from arm junction to top_y.
    # The side that the arm exits from (inner) only goes up to arm_y;
    # the outer side continues all the way to top_y.
    outer_x = cx - sign * sw   # outer edge of shaft (away from turn)
    inner_x = cx + sign * sw   # inner edge of shaft (toward turn)

    return QPolygonF([
        # bottom corners of vertical shaft
        QPointF(outer_x, base_y),
        QPointF(inner_x, base_y),
        # inner edge up to arm bottom junction
        QPointF(inner_x, h_bot),
        # bottom of horizontal arm out to arrowhead base
        QPointF(neck_x,  h_bot),
        # arrowhead lower flare
        QPointF(neck_x,  arm_y + hw),
        # arrowhead tip
        QPointF(arm_end_x, arm_y),
        # arrowhead upper flare
        QPointF(neck_x,  arm_y - hw),
        # top of horizontal arm back to inner shaft face
        QPointF(neck_x,  h_top),
        QPointF(inner_x, h_top),
        # inner edge continues up to top of shaft
        QPointF(inner_x, top_y),
        # top cap of shaft
        QPointF(outer_x, top_y),
        # outer edge down (outer has no arm interruption)
        # (polygon auto-closes outer_x, top_y → outer_x, base_y)
    ])


# ── NavPanel ──────────────────────────────────────────────────────────────────

class NavPanel(QWidget):
    """Dark rounded-rect panel with arrow + distance, overlapping gauge bottoms."""

    def __init__(self, font_family: str, parent=None) -> None:
        super().__init__(parent)
        self.font_family = font_family
        self._arrow  = 0
        self._dist   = ""
        self._active = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_instruction(self, arrow: int, dist_text: str, active: bool) -> None:
        changed = (arrow != self._arrow
                   or dist_text != self._dist
                   or active != self._active)
        self._arrow  = arrow
        self._dist   = dist_text
        self._active = active
        if changed:
            self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Rounded rect fill + border
        border_col = QColor("#38404e") if self._active else QColor("#22293a")
        p.setPen(QPen(border_col, 1.5))
        p.setBrush(QColor(_BG))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 18, 18)

        if not self._active:
            f = QFont(self.font_family, 11)
            f.setStyleHint(QFont.StyleHint.SansSerif)
            p.setFont(f)
            p.setPen(QColor("#2e3850"))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter,
                       "No navigation")
            return

        # Arrow zone: left 36 % of panel
        zone_w   = w * 0.36
        arrow_cx = zone_w / 2.0
        arrow_cy = h / 2.0
        a_size   = h * 0.64

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawPolygon(_arrow_polygon(arrow_cx, arrow_cy, a_size, self._arrow))

        # Thin divider
        p.setPen(QPen(QColor("#2a3242"), 1))
        p.drawLine(QPointF(zone_w, 10), QPointF(zone_w, h - 10))

        # Distance text — regular weight sans-serif
        df = QFont(self.font_family, 26)
        df.setWeight(QFont.Weight.Normal)
        df.setStyleHint(QFont.StyleHint.SansSerif)
        p.setFont(df)
        p.setPen(QColor("#ffffff"))
        p.drawText(
            QRectF(zone_w + 18, 0, w - zone_w - 24, h),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self._dist,
        )


# ── Dashboard ─────────────────────────────────────────────────────────────────

class Dashboard(QWidget):
    """Minimalist automotive instrument cluster."""

    _closeRequested = Signal()

    def __init__(
            self,
            data_service: DataService,
            fonts: FontDB,
            ui_refresh_time: int = 100,
            columns: int = 2,
            parent=None,
        ) -> None:
        super().__init__(parent)
        self.data_service = data_service
        self.fonts = fonts
        self._gauges: dict[UUID, GaugeWidget] = {}
        self._allow_close = False

        self.setStyleSheet(f"background-color: {_BG};")
        self._build_gauges()
        self.showFullScreen()

        self._timer = QTimer(self)
        self._timer.setInterval(ui_refresh_time)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_gauges(self) -> None:
        db   = self.data_service.board
        font = self.fonts.dial_numeric_font

        # Shared style for all gauges
        gkw = dict(
            dial_font=font,
            needle_color="#f0f0f0",
            tick_color="#f0f0f0",
            label_color="#ffffff",
            rim_color="#ffffff",
            bg_color=_BG,
            rim_width=1.6,
        )

        # ── Connection label (top-centre) ─────────────────────────────────
        self._connection_label = QLabel(self)
        self._connection_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._connection_label.setStyleSheet(
            f"QLabel {{ color: #7a8499; font-size: 11px; font-weight: 400;"
            f" font-family: '{font}'; background: transparent; }}"
        )
        self._connection_label.setText(f"{APP_NAME}: Disconnected")
        self._connection_label.setGeometry(0, 4, _W, _CONN_H)

        # ── Speedometer (left) ────────────────────────────────────────────
        # Arc: -135° (lower-left = 0 km/h) → +45° (upper-right = 180 km/h)
        # At val=80:  -135 + (80/180)*180 = -135+80 = -55°  ≈ upper-left ✓
        sm = db.speedometer.spec
        spd = GaugeWidget(
            sensor_id=sm.id,
            name=sm.name,
            unit=sm.unit,
            min_val=0,
            max_val=180,
            start_angle=-135.0,
            end_angle=45.0,
            sparse_labels=[(0, "0"), (60, "60"), (120, "120"), (180, "180")],
            label_font_size=14,
            sparse_tick_step=20,
            sparse_tick_subdivisions=2,
            sparse_unit_label="km/h",
            parent=self,
            **gkw,
        )
        spd.setGeometry(_LEFT_CX - _LARGE_R, _LARGE_CY - _LARGE_R,
                        _LARGE_D, _LARGE_D)
        self._gauges[sm.id] = spd

        # ── RPM gauge (right) ─────────────────────────────────────────────
        # Mirror arc: +135° (lower-right = 1) → -45° (upper-left = 10)
        # At val=5:  135 + (4/9)*(-180) = 135-80 = +55°  ≈ upper-right ✓
        en = db.engine.spec
        rpm = GaugeWidget(
            sensor_id=en.id,
            name=en.name,
            unit="x1000 RPM",
            min_val=1,
            max_val=10,
            start_angle=135.0,
            end_angle=-45.0,
            sparse_labels=[(1, "1"), (4, "4"), (7, "7"), (10, "10")],
            label_font_size=14,
            sparse_tick_step=1,
            sparse_tick_subdivisions=2,
            sparse_unit_label="rpm",
            parent=self,
            **gkw,
        )
        rpm.setGeometry(_RIGHT_CX - _LARGE_R, _LARGE_CY - _LARGE_R,
                        _LARGE_D, _LARGE_D)
        self._gauges[en.id] = rpm

        # ── Fuel gauge (small, centred, shifted down) ─────────────────────
        # Arc: -90° (left = E) → +90° (right = F), sweeps across top.
        # Centre is at y=290 so bottom (y=355) is partially behind nav panel.
        fl = db.fuel.spec
        fuel = GaugeWidget(
            sensor_id=fl.id,
            name=fl.name,
            unit="L",
            min_val=fl.min,
            max_val=fl.max,
            start_angle=-90.0,
            end_angle=90.0,
            sparse_labels=[(fl.min, "E"), (fl.max, "F")],
            label_font_size=11,
            sparse_tick_step=2.5,
            sparse_tick_subdivisions=2,
            sparse_low_threshold=2.5,
            parent=self,
            **gkw,
        )
        fuel.setGeometry(_FUEL_CX - _SMALL_R, _FUEL_CY - _SMALL_R,
                         _SMALL_D, _SMALL_D)
        self._gauges[fl.id] = fuel

        # ── Navigation panel ──────────────────────────────────────────────
        self._nav_panel = NavPanel(font_family=font, parent=self)
        self._nav_panel.setGeometry(_NAV_X, _NAV_Y, _NAV_W, _NAV_H)
        self._nav_panel.set_instruction(0, "", False)

        # Z-order: large gauges → fuel above → nav panel + label on top
        spd.lower()
        rpm.lower()
        fuel.raise_()
        self._nav_panel.raise_()
        self._connection_label.raise_()

    # ── Refresh ───────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        snapshot = self.data_service.get_data_snapshot()

        for sensor_id, gauge in self._gauges.items():
            reading = snapshot.get(sensor_id)
            if reading is None:
                continue
            ok = getattr(reading, "status", SensorStatus.OK) == SensorStatus.OK

            if sensor_id == UUID.ENGINE:
                # Sensor: 0–10 000 RPM → gauge scale 1–10
                raw = reading.value if ok and not math.isnan(reading.value) else 1.0
                gauge.set_value(max(1.0, raw / 1000.0), ok=ok)
            else:
                gauge.set_value(reading.value, ok=ok)

        # Connection label
        conn_rec = snapshot.get(UUID.STATUS)
        name_rec = snapshot.get(UUID.DEVICE_NAME)
        connected   = bool(conn_rec.value) if conn_rec else False
        device_name = str(name_rec.value).strip() if name_rec else ""
        if connected:
            conn_text  = f"{APP_NAME}  ·  Connected to {device_name or 'Unknown'}"
            conn_color = "#9aa3b8"
        else:
            conn_text  = f"{APP_NAME}  ·  Disconnected"
            conn_color = "#505868"
        self._connection_label.setText(conn_text)
        self._connection_label.setStyleSheet(
            f"QLabel {{ color: {conn_color}; font-size: 11px; font-weight: 400;"
            " background: transparent; }"
        )

        # Navigation panel
        nav_rec = snapshot.get(UUID.NAV_WRITE)
        if nav_rec is not None and getattr(nav_rec, "value", None) is not None:
            m = nav_rec.value
            if m.type.value == "clear":
                self._nav_panel.set_instruction(0, "", False)
            else:
                mv = m.type.value.lower()
                arrow = -1 if "left" in mv else (1 if "right" in mv else 0)
                dist  = m.dist
                dist_text = f"{int(dist)}{m.dist_unit}" if dist >= 1 \
                            else f"{dist:.1f}{m.dist_unit}"
                self._nav_panel.set_instruction(arrow, dist_text, True)

    # ── Window lifecycle ──────────────────────────────────────────────────────

    def show(self) -> None:
        info("Showing Dashboard", __name__)
        super().show()

    def attach_close_evt(self, evt: Callable) -> None:
        self._closeRequested.connect(evt)

    def closeEvent(self, event) -> None:
        if self._allow_close:
            event.accept()
        else:
            event.ignore()
            self._closeRequested.emit()

    def allow_close(self) -> None:
        self._allow_close = True
