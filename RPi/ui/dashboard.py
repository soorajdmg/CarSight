import math
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QWidget

from defs import APP_NAME, FontDB, ManeuverType, SensorStatus, UUID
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


# ── Arrow drawing helpers ──────────────────────────────────────────────────────

def _draw_straight_arrow(p: QPainter, cx, cy, s, sw, hw, hh) -> None:
    tip_y  = cy - s
    base_y = cy + s
    neck_y = tip_y + hh
    p.drawPolygon(QPolygonF([
        QPointF(cx - sw, base_y),
        QPointF(cx - sw, neck_y),
        QPointF(cx - hw, neck_y),
        QPointF(cx,      tip_y),
        QPointF(cx + hw, neck_y),
        QPointF(cx + sw, neck_y),
        QPointF(cx + sw, base_y),
    ]))


def _draw_turn_arrow(p: QPainter, cx, cy, s, sw, hw, hh, sign: float) -> None:
    top_y  = cy - s
    base_y = cy + s * 0.55
    arm_y  = cy - s * 0.12
    arm_end_x = cx + sign * s
    neck_x    = arm_end_x - sign * hh
    h_top = arm_y - sw
    h_bot = arm_y + sw
    outer_x = cx - sign * sw
    inner_x = cx + sign * sw
    p.drawPolygon(QPolygonF([
        QPointF(outer_x, base_y),
        QPointF(inner_x, base_y),
        QPointF(inner_x, h_bot),
        QPointF(neck_x,  h_bot),
        QPointF(neck_x,  arm_y + hw),
        QPointF(arm_end_x, arm_y),
        QPointF(neck_x,  arm_y - hw),
        QPointF(neck_x,  h_top),
        QPointF(inner_x, h_top),
        QPointF(inner_x, top_y),
        QPointF(outer_x, top_y),
    ]))


def _draw_slight_arrow(p: QPainter, cx, cy, s, sw, hw, hh, sign: float) -> None:
    """Diagonal upward arrow angled ~45° toward the turn side."""
    # Tip is offset toward sign, base is offset away
    tip_x  = cx + sign * s * 0.55
    tip_y  = cy - s * 0.72
    base_x = cx - sign * s * 0.42
    base_y = cy + s * 0.72
    # Direction vector along shaft
    dx = tip_x - base_x
    dy = tip_y - base_y
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length   # unit along shaft
    px, py = -uy, ux                     # perpendicular (rotated 90° CCW)
    # Neck point (where head meets shaft)
    neck_x = tip_x - ux * hh * 1.1
    neck_y = tip_y - uy * hh * 1.1
    p.drawPolygon(QPolygonF([
        QPointF(base_x + px * sw, base_y + py * sw),
        QPointF(neck_x + px * sw, neck_y + py * sw),
        QPointF(neck_x + px * hw, neck_y + py * hw),
        QPointF(tip_x,            tip_y),
        QPointF(neck_x - px * hw, neck_y - py * hw),
        QPointF(neck_x - px * sw, neck_y - py * sw),
        QPointF(base_x - px * sw, base_y - py * sw),
    ]))


def _draw_uturn_arrow(p: QPainter, cx, cy, s, sw, hw, hh, sign: float) -> None:
    """U-turn: two parallel vertical shafts connected by a filled semicircular cap at top.
    Drawn as a solid filled shape — no strokes, so it looks like the other arrows."""
    shaft_w  = sw * 1.1          # half-width of each shaft
    gap      = s * 0.30          # half-distance between shaft centres
    top_y    = cy - s * 0.55     # top of shafts (where cap begins)
    base_y   = cy + s * 0.60     # bottom of shafts

    left_cx  = cx - gap          # centre x of left shaft
    right_cx = cx + gap          # centre x of right shaft

    # Filled semicircular cap connecting the two shafts at the top
    # Outer radius = gap + shaft_w, inner radius = gap - shaft_w
    cap_r_out = gap + shaft_w
    cap_r_in  = gap - shaft_w
    cap_cy    = top_y            # cap centre at top of shafts

    # Build the entire shape as one filled polygon:
    # Right shaft outer edge down → arrowhead → right shaft inner edge up →
    # inner semicap (CW) → left shaft inner edge down → left shaft outer edge up →
    # outer semicap (CCW back)
    # Instead: use QPainterPath with arcTo for smooth cap
    path = QPainterPath()
    # Start bottom-left of left shaft (outer left)
    path.moveTo(left_cx - shaft_w, base_y)
    # Up left shaft outer edge to cap
    path.lineTo(left_cx - shaft_w, cap_cy)
    # Outer semicap: CCW from left to right (180° → 0°, sweep -180°)
    path.arcTo(QRectF(cx - cap_r_out, cap_cy - cap_r_out,
                      cap_r_out * 2, cap_r_out * 2),
               180, -180)
    # Down right shaft outer edge to arrowhead neck
    path.lineTo(right_cx + shaft_w, base_y - hh * 1.1)
    # Arrowhead right wing
    path.lineTo(right_cx + hw, base_y - hh * 1.1)
    # Arrowhead tip
    path.lineTo(right_cx, base_y)
    # Arrowhead left wing
    path.lineTo(right_cx - hw, base_y - hh * 1.1)
    # Up right shaft inner edge to inner cap
    path.lineTo(right_cx - shaft_w, base_y - hh * 1.1)
    path.lineTo(right_cx - shaft_w, cap_cy)
    # Inner semicap: CW from right to left (0° → 180°, sweep +180°)
    path.arcTo(QRectF(cx - cap_r_in, cap_cy - cap_r_in,
                      cap_r_in * 2, cap_r_in * 2),
               0, 180)
    # Down left shaft inner edge to bottom
    path.lineTo(left_cx + shaft_w, base_y)
    path.closeSubpath()

    p.setBrush(QColor("#ffffff"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(path)


def _draw_roundabout_arrow(p: QPainter, cx, cy, s, sw, hw, hh) -> None:
    """Roundabout: filled annular arc (~270°) + tangential arrowhead at exit.
    Drawn as a filled QPainterPath donut sector — same visual weight as other icons."""
    r_out  = s * 0.52
    r_in   = r_out - sw * 2.0   # ring thickness = 2 × shaft half-width
    # Arc: CCW from bottom (270° in Qt = 6 o'clock) sweeping 270° CCW
    # Qt angles: 0°=3-o'clock, CCW positive
    # Start at bottom (270°), sweep 270° CCW → ends at 270+270=540 → mod 360 = 180° (9-o'clock / left)
    # We want exit at top-right → let's start at bottom (270°) sweep 270° CCW → exit at 270+270=180° which is left.
    # Instead: start at 270° (bottom), sweep -270° (CW) → exit at 270-270=0° (right/3-o'clock).
    # Exit at 0° (right), tangent pointing upward. That's clean.
    start_deg  = 270    # bottom
    sweep_deg  = -270   # CW sweep → exit at right side (0°)

    # Outer arc path (CW) then inner arc path (CCW back) = filled ring sector
    path = QPainterPath()
    # Outer arc CW from bottom to right
    path.arcMoveTo(QRectF(cx - r_out, cy - r_out, r_out * 2, r_out * 2), start_deg)
    path.arcTo(QRectF(cx - r_out, cy - r_out, r_out * 2, r_out * 2),
               start_deg, sweep_deg)
    # Connect to inner arc at exit end (right side, 0°)
    path.lineTo(cx + r_in, cy)
    # Inner arc CCW back from right to bottom
    path.arcTo(QRectF(cx - r_in, cy - r_in, r_in * 2, r_in * 2),
               0, 270)   # CCW from right back to bottom
    path.closeSubpath()

    p.setBrush(QColor("#ffffff"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawPath(path)

    # Arrowhead at exit (right side, 0° = cx+r_out, cy)
    # Tangent at 0° going CW = pointing upward (-y direction)
    # Tip of arrowhead: extend outward from arc end tangentially (upward)
    tip_x  = cx + r_out - sw        # mid-ring x at exit
    tip_y  = cy - hh * 1.2          # tip points upward
    neck_y = cy
    p.drawPolygon(QPolygonF([
        QPointF(tip_x - hw * 0.9, neck_y),
        QPointF(tip_x + hw * 0.9, neck_y),
        QPointF(tip_x,            tip_y),
    ]))


def _draw_arrive_arrow(p: QPainter, cx, cy, s, sw, hw, hh) -> None:
    """Downward arrow with a horizontal bar at the bottom — destination reached."""
    tip_y  = cy + s * 0.55
    base_y = cy - s * 0.72
    neck_y = tip_y - hh
    # Downward arrow shaft + head
    p.drawPolygon(QPolygonF([
        QPointF(cx - sw, base_y),
        QPointF(cx - sw, neck_y),
        QPointF(cx - hw, neck_y),
        QPointF(cx,      tip_y),
        QPointF(cx + hw, neck_y),
        QPointF(cx + sw, neck_y),
        QPointF(cx + sw, base_y),
    ]))
    # Horizontal bar below arrowhead
    bar_y  = tip_y + sw * 1.6
    bar_hw = hw * 1.1
    bar_h  = sw * 1.2
    p.drawRect(QRectF(cx - bar_hw, bar_y, bar_hw * 2, bar_h))


# ── NavPanel ──────────────────────────────────────────────────────────────────

class NavPanel(QWidget):
    """Dark rounded-rect panel with arrow + distance, overlapping gauge bottoms."""

    def __init__(self, font_family: str, parent=None) -> None:
        super().__init__(parent)
        self.font_family = font_family
        self._maneuver = ManeuverType.CLEAR
        self._dist     = ""
        self._active   = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_instruction(self, maneuver: ManeuverType, dist_text: str, active: bool) -> None:
        changed = (maneuver != self._maneuver
                   or dist_text != self._dist
                   or active != self._active)
        self._maneuver = maneuver
        self._dist     = dist_text
        self._active   = active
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

        # Arrow zone: left 36% of panel
        zone_w   = w * 0.36
        arrow_cx = zone_w / 2.0
        arrow_cy = h / 2.0
        a_size   = h * 0.64
        s  = a_size / 2.0
        sw = s * 0.16
        hw = s * 0.44
        hh = s * 0.38

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))

        m = self._maneuver
        if m == ManeuverType.STRAIGHT:
            _draw_straight_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh)
        elif m == ManeuverType.LEFT:
            _draw_turn_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh, sign=-1.0)
        elif m == ManeuverType.RIGHT:
            _draw_turn_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh, sign=1.0)
        elif m == ManeuverType.SLIGHTLEFT:
            _draw_slight_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh, sign=-1.0)
        elif m == ManeuverType.SLIGHTRIGHT:
            _draw_slight_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh, sign=1.0)
        elif m == ManeuverType.UTURN:
            _draw_uturn_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh, sign=1.0)
        elif m == ManeuverType.ROUNDABOUT:
            _draw_roundabout_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh)
        elif m == ManeuverType.ARRIVE:
            _draw_arrive_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh)
        else:
            # Fallback: straight
            _draw_straight_arrow(p, arrow_cx, arrow_cy, s, sw, hw, hh)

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
        # self.showFullScreen()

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
            f"QLabel {{ color: #fff; font-family: '{font}'; background: transparent; }}"
        )
        fnt = self._connection_label.font()
        fnt.setPointSize(12)
        fnt.setWeight(QFont.Weight.DemiBold)
        self._connection_label.setFont(fnt)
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

        # ── Turn indicators (centred over the two large dials) ────────────
        self._left_indicator = QLabel("←", self)
        self._right_indicator = QLabel("→", self)
        for indicator in (self._left_indicator, self._right_indicator):
            indicator.setAlignment(Qt.AlignmentFlag.AlignCenter)
            indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            indicator.setStyleSheet(
                "QLabel { color: #505868; background: transparent; }"
            )
            indicator_font = QFont(font)
            indicator_font.setPointSize(34)
            indicator_font.setWeight(QFont.Weight.Bold)
            indicator.setFont(indicator_font)

        indicator_size = 30
        # Keep the two arrows together at the midpoint between the large dials.
        # Each arrow remains a separate label so its active state can be colored
        # independently. The group is centred at x=400, y=_LARGE_CY.
        indicator_group_width = indicator_size * 2
        indicator_group_x = (_W - indicator_group_width) // 2
        indicator_y = _LARGE_CY - 150
        self._left_indicator.setGeometry(
            indicator_group_x,
            indicator_y,
            indicator_size,
            indicator_size,
        )
        self._right_indicator.setGeometry(
            indicator_group_x + indicator_size,
            indicator_y,
            indicator_size,
            indicator_size,
        )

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
        self._nav_panel.set_instruction(ManeuverType.CLEAR, "", False)

        # Z-order: large gauges → fuel above → nav panel + label on top
        spd.lower()
        rpm.lower()
        fuel.raise_()
        self._nav_panel.raise_()
        self._connection_label.raise_()
        self._left_indicator.raise_()
        self._right_indicator.raise_()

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

        # Turn indicators: -1 = left, +1 = right, 0 = off.
        # Keep both arrows dim when inactive; illuminate only the active side.
        turn_rec = snapshot.get(UUID.TURN_INDICATOR)
        turn_value = 0.0
        if turn_rec is not None and getattr(turn_rec, "status", SensorStatus.OK) == SensorStatus.OK:
            try:
                turn_value = float(turn_rec.value)
                if not math.isfinite(turn_value):
                    turn_value = 0.0
            except (TypeError, ValueError):
                turn_value = 0.0

        inactive_color = "#505868"
        active_color = "#00e676"
        self._left_indicator.setStyleSheet(
            f"QLabel {{ color: {active_color if turn_value < -0.5 else inactive_color}; background: transparent; }}"
        )
        self._right_indicator.setStyleSheet(
            f"QLabel {{ color: {active_color if turn_value > 0.5 else inactive_color}; background: transparent; }}"
        )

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
        self._connection_label.setStyleSheet(f"color: {conn_color};")

        # Navigation panel
        nav_rec = snapshot.get(UUID.NAV_WRITE)
        if nav_rec is not None and getattr(nav_rec, "value", None) is not None:
            m = nav_rec.value
            if m.type == ManeuverType.CLEAR:
                self._nav_panel.set_instruction(ManeuverType.CLEAR, "", False)
            else:
                dist      = m.dist
                dist_text = f"{int(dist)}{m.dist_unit}" if dist >= 1 \
                            else f"{dist:.1f}{m.dist_unit}"
                self._nav_panel.set_instruction(m.type, dist_text, True)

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
