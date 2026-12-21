import math
from typing import Optional
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from defs import UUID


class GaugeWidget(QWidget):
    """
    A minimalist circular gauge.

    Two rendering modes:
    - Default (sparse_labels=None): draws evenly-spaced major/minor ticks,
      auto-generated numeric labels, and a digital readout.
    - Sparse (sparse_labels=[...]): draws ONLY the rim circle, the needle,
      and the explicitly supplied (value, label) pairs — no ticks, no readout.
    """

    def __init__(
            self,
            sensor_id: UUID,
            name: str,
            unit: str,
            min_val: float = 0,
            max_val: float = 100,
            start_angle: float = -135.0,
            end_angle: float = 135.0,
            parent=None,
            major_step: float = 20,
            dial_font: str = "",
            minor_divisions: int = 1,
            needle_color: str = "#f0f0f0",
            tick_color: str = "#d0d4dc",
            label_color: str = "#ffffff",
            rim_color: str = "#ffffff",
            bg_color: str = "#0d0f14",
            rim_width: float = 1.5,
            # Sparse mode: list of (value, display_string) — disables ticks/readout
            sparse_labels: Optional[list[tuple[float, str]]] = None,
            label_font_size: float = 0.0,   # 0 = auto
            # Sparse-mode tick marks (ignored when sparse_labels is None)
            sparse_tick_step: float = 0.0,         # major tick interval in value units; 0 = no ticks
            sparse_tick_subdivisions: int = 1,     # minor ticks per major interval
            sparse_tick_color: str = "#2e3850",    # very dim by default
            # Unit label shown dimly inside the circle below the pivot
            sparse_unit_label: str = "",
            # Low-zone highlight: ticks and labels at or below this value turn red
            sparse_low_threshold: Optional[float] = None,
            sparse_low_color: str = "#e53935",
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
        self.major_step = max(1e-6, min(max_val / 2, major_step))
        self.minor_divisions = max(1, minor_divisions)
        self.needle_color = needle_color
        self.tick_color = tick_color
        self.label_color = label_color
        self.rim_color = rim_color
        self.bg_color = bg_color
        self.rim_width = rim_width
        self.sparse_labels = sparse_labels   # None → classic mode
        self.label_font_size = label_font_size
        self.sparse_tick_step = sparse_tick_step
        self.sparse_tick_subdivisions = max(1, sparse_tick_subdivisions)
        self.sparse_tick_color = sparse_tick_color
        self.sparse_unit_label = sparse_unit_label
        self.sparse_low_threshold = sparse_low_threshold
        self.sparse_low_color = sparse_low_color

        self._target = min_val
        self._current = min_val
        self._ok = True
        self.setMinimumSize(100, 100)

        self._anim = QTimer(self)
        self._anim.setInterval(16)
        self._anim.timeout.connect(self._tick_animation)
        self._anim.start()

    # ── Value API ─────────────────────────────────────────────────────────────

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

    # ── Geometry helper ───────────────────────────────────────────────────────

    def _val_to_deg(self, val: float) -> float:
        span = max(1e-6, self.max_val - self.min_val)
        t = max(0.0, min(1.0, (val - self.min_val) / span))
        return self.start_angle + t * (self.end_angle - self.start_angle)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        size = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        radius = size * 0.46          # slightly larger — rim is thinner

        if self.sparse_labels is not None:
            self._paint_sparse(p, cx, cy, radius, size)
        else:
            self._paint_classic(p, cx, cy, radius, size)

    # ── Sparse (minimalist) mode ──────────────────────────────────────────────

    def _paint_sparse(self, p: QPainter, cx, cy, radius, size) -> None:
        # Background fill
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.bg_color))
        p.drawEllipse(QPointF(cx, cy), radius, radius)

        # Thin rim circle only
        p.setPen(QPen(QColor(self.rim_color), self.rim_width, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), radius, radius)

        # Optional tick marks along the arc
        if self.sparse_tick_step > 0:
            span      = max(1e-6, self.max_val - self.min_val)
            n_major   = int(round(span / self.sparse_tick_step))
            n_minor   = n_major * self.sparse_tick_subdivisions
            outer_r   = radius * 0.93
            maj_inner = radius * 0.83    # major tick inner radius
            min_inner = radius * 0.88    # minor tick inner radius
            maj_w     = max(1.2, size * 0.009)
            min_w     = max(0.8, size * 0.005)
            for i in range(n_minor + 1):
                val = self.min_val + (i / max(1, n_minor)) * span
                deg = self._val_to_deg(val)
                rad = math.radians(deg - 90.0)
                is_major = (i % self.sparse_tick_subdivisions) == 0
                inner_r  = maj_inner if is_major else min_inner
                pw       = maj_w     if is_major else min_w
                in_low = (self.sparse_low_threshold is not None
                          and val <= self.sparse_low_threshold)
                col = QColor(self.sparse_low_color) if in_low else QColor(self.sparse_tick_color)
                p1 = QPointF(cx + math.cos(rad) * inner_r, cy + math.sin(rad) * inner_r)
                p2 = QPointF(cx + math.cos(rad) * outer_r, cy + math.sin(rad) * outer_r)
                p.setPen(QPen(col, pw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(p1, p2)

        # Sparse numeric labels — regular weight, clean sans-serif
        fs = self.label_font_size if self.label_font_size > 0 else max(8.0, size * 0.072)
        font = QFont(self.dial_font, int(fs))
        font.setWeight(QFont.Weight.Normal)
        font.setStyleHint(QFont.StyleHint.SansSerif)
        p.setFont(font)
        p.setPen(QColor(self.label_color))
        label_r = radius * 0.70     # labels sit just inside the rim

        for val, text in self.sparse_labels:
            deg = self._val_to_deg(val)
            rad = math.radians(deg - 90.0)
            lx = cx + math.cos(rad) * label_r
            ly = cy + math.sin(rad) * label_r
            box_half_w = size * 0.12
            box_half_h = size * 0.09
            rect = QRectF(lx - box_half_w, ly - box_half_h,
                          box_half_w * 2, box_half_h * 2)
            in_low = (self.sparse_low_threshold is not None
                      and val <= self.sparse_low_threshold)
            p.setPen(QColor(self.sparse_low_color) if in_low else QColor(self.label_color))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

        # Unit label — dim, small, below the pivot inside the circle
        if self.sparse_unit_label:
            uf = QFont(self.dial_font, int(max(7.0, size * 0.047)))
            uf.setWeight(QFont.Weight.Normal)
            uf.setStyleHint(QFont.StyleHint.SansSerif)
            p.setFont(uf)
            p.setPen(QColor("#3a4255"))   # very muted, barely visible
            unit_rect = QRectF(cx - radius * 0.5, cy + radius * 0.30,
                               radius, radius * 0.24)
            p.drawText(unit_rect, Qt.AlignmentFlag.AlignCenter, self.sparse_unit_label)

        # Needle
        self._draw_needle(p, cx, cy, radius, size)

    # ── Classic (tick + readout) mode ─────────────────────────────────────────

    def _paint_classic(self, p: QPainter, cx, cy, radius, size) -> None:
        # Background
        dial_rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        p.setPen(QPen(QColor(self.rim_color), max(1.5, size * 0.012)))
        p.setBrush(QColor(self.bg_color))
        p.drawEllipse(dial_rect)

        total_steps = int(round((self.max_val - self.min_val) / self.major_step))
        total_minor = total_steps * self.minor_divisions

        for i in range(total_minor + 1):
            val = self.min_val + (i / max(1, total_minor)) * (self.max_val - self.min_val)
            deg = self._val_to_deg(val)
            rad = math.radians(deg - 90.0)
            is_major = (i % self.minor_divisions) == 0
            outer_r = radius * 0.90
            inner_r = radius * (0.76 if is_major else 0.84)
            p1 = QPointF(cx + math.cos(rad) * inner_r, cy + math.sin(rad) * inner_r)
            p2 = QPointF(cx + math.cos(rad) * outer_r, cy + math.sin(rad) * outer_r)
            pen_color = QColor(self.tick_color) if is_major else QColor("#555c6a")
            pen_w = max(2.0, size * 0.011) if is_major else max(1.0, size * 0.005)
            p.setPen(QPen(pen_color, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(p1, p2)

            if is_major:
                label_r = radius * 0.62
                lx = cx + math.cos(rad) * label_r
                ly = cy + math.sin(rad) * label_r
                fs = self.label_font_size if self.label_font_size > 0 else max(5.0, size * 0.038)
                font = QFont(self.dial_font, int(fs), QFont.Weight.Bold)
                p.setFont(font)
                p.setPen(QColor(self.label_color))
                lr = QRectF(lx - size * 0.09, ly - size * 0.06, size * 0.18, size * 0.12)
                p.drawText(lr, Qt.AlignmentFlag.AlignCenter, f"{int(round(val))}")

        self._draw_needle(p, cx, cy, radius, size)

        # Center cap
        cap_r = max(5.0, size * 0.038)
        p.setBrush(QColor("#1c2030"))
        p.setPen(QPen(QColor(self.rim_color), max(1.2, size * 0.007)))
        p.drawEllipse(QPointF(cx, cy), cap_r, cap_r)

        # Digital readout
        val_str = "ERR" if not self._ok else f"{self._current:.0f}"
        vf = QFont(self.dial_font)
        vf.setPointSizeF(max(10.0, size * 0.085))
        p.setFont(vf)
        p.setPen(QColor("#f9fafb") if self._ok else QColor("#ef4444"))
        rr = QRectF(cx - radius * 0.45, cy + radius * 0.28, radius * 0.90, radius * 0.30)
        p.drawText(rr, Qt.AlignmentFlag.AlignCenter, val_str)

        uf = QFont(self.dial_font)
        uf.setPointSizeF(max(7.0, size * 0.038))
        p.setFont(uf)
        p.setPen(QColor("#888e9a"))
        ur = QRectF(cx - radius * 0.45, cy + radius * 0.52, radius * 0.90, radius * 0.20)
        p.drawText(ur, Qt.AlignmentFlag.AlignCenter, self.unit)

    # ── Shared needle ─────────────────────────────────────────────────────────

    def _draw_needle(self, p: QPainter, cx, cy, radius, size) -> None:
        angle = self._val_to_deg(self._current)
        p.save()
        p.translate(cx, cy)
        p.rotate(angle)

        needle_len = radius * 0.55
        tail_len   = radius * 0.14
        # Thin needle: drawn as a line with rounded cap for cleanliness
        pen = QPen(QColor(self.needle_color),
                   max(1.5, size * 0.013),
                   Qt.PenStyle.SolidLine,
                   Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(0.0, tail_len), QPointF(0.0, -needle_len))

        # Tiny pivot dot
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.needle_color))
        pivot_r = max(3.0, size * 0.022)
        p.drawEllipse(QPointF(0, 0), pivot_r, pivot_r)

        p.restore()
