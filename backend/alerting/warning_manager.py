"""Warning manager — evaluates all 5 warning rules from CONTEXT.md.

Warning rules (all thresholds loaded from config):
  FUEL_LOW    — fuel ≤ warning(15%) → "warning"; ≤ critical(5%) → "critical"
  BATT_LOW    — battery < warning(11.8V) → "warning"; < critical(11.0V) → "critical"
  BATT_HIGH   — battery > warning(14.8V) → "warning"; > critical(15.2V) → "critical"
  TEMP_HIGH   — engine_temp > warning(105°C) → "warning"; > critical(115°C) → "critical"
  OVERSPEED   — speed > limit(80 km/h) → "warning"
  SENSOR_FAULT — fuel/battery FAULT status → "critical" (auto-clears on recovery)

Hysteresis rule:
  A warning clears only when the value moves back past threshold BY hysteresis margin.
  E.g. FUEL_LOW warning fires at ≤15%, clears only when fuel ≥ 15+2 = 17%.

Latching:
  Critical warnings stay active until ack_warning() is called, even if value recovers.
  Warning/info auto-clear (with hysteresis).

Each warning: id, level ("info"/"warning"/"critical"), active, latched
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from core.signal_record import SignalRecord
from core.state_store import StateStore


@dataclass
class Warning:
    id: str
    level: str        # "info" | "warning" | "critical"
    active: bool = False
    latched: bool = False


class WarningManager:
    """Subscribes to state_store; evaluates warning rules on every update."""

    def __init__(self, store: StateStore, config: dict[str, Any]) -> None:
        self._store = store
        self._thr = config["thresholds"]
        self._warnings: dict[str, Warning] = {
            "FUEL_LOW":     Warning(id="FUEL_LOW",     level="info"),
            "BATT_LOW":     Warning(id="BATT_LOW",     level="info"),
            "BATT_HIGH":    Warning(id="BATT_HIGH",    level="info"),
            "TEMP_HIGH":    Warning(id="TEMP_HIGH",    level="info"),
            "OVERSPEED":    Warning(id="OVERSPEED",    level="info"),
            "SENSOR_FAULT": Warning(id="SENSOR_FAULT", level="critical"),
        }
        store.subscribe(self._on_update)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def active_warnings(self) -> list[Warning]:
        """Return list of currently active warnings."""
        return [w for w in self._warnings.values() if w.active]

    def ack_warning(self, warning_id: str) -> None:
        """Acknowledge (unlatch) a critical warning."""
        w = self._warnings.get(warning_id)
        if w and w.latched:
            w.latched = False
            # If the underlying condition is gone, deactivate
            snapshot = self._store.snapshot()
            self._evaluate_all(snapshot)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_update(self, record: SignalRecord) -> None:
        """Called synchronously by StateStore on every update."""
        snapshot = self._store.snapshot()
        self._evaluate_all(snapshot)

    def _evaluate_all(self, snapshot: dict[str, SignalRecord]) -> None:
        self._eval_fuel(snapshot.get("fuel"))
        self._eval_battery(snapshot.get("battery"))
        self._eval_temp(snapshot.get("engine_temp"))
        self._eval_speed(snapshot.get("speed"))
        self._eval_sensor_fault(snapshot)

    # --- FUEL_LOW -------------------------------------------------------
    def _eval_fuel(self, rec: SignalRecord | None) -> None:
        if rec is None or rec.status in ("STALE",):
            return
        t = self._thr["fuel"]
        warn_thr: float = t["warning"]
        crit_thr: float = t["critical"]
        hyst: float    = t["hysteresis"]
        v = rec.value
        w = self._warnings["FUEL_LOW"]

        if v <= crit_thr:
            self._activate(w, "critical")
        elif v <= warn_thr:
            self._activate(w, "warning")
        else:
            # Clear if above threshold + hysteresis
            if w.active and not w.latched:
                current_thr = crit_thr if w.level == "critical" else warn_thr
                if v >= current_thr + hyst:
                    self._deactivate(w)

    # --- BATT_LOW -------------------------------------------------------
    def _eval_battery(self, rec: SignalRecord | None) -> None:
        if rec is None or rec.status in ("STALE", "FAULT"):
            return
        tl = self._thr["battery_low"]
        th = self._thr["battery_high"]
        v = rec.value

        wl = self._warnings["BATT_LOW"]
        wh = self._warnings["BATT_HIGH"]

        # Low
        if v < tl["critical"]:
            self._activate(wl, "critical")
        elif v < tl["warning"]:
            self._activate(wl, "warning")
        else:
            if wl.active and not wl.latched:
                clear_thr = tl["critical"] if wl.level == "critical" else tl["warning"]
                if v >= clear_thr + tl["hysteresis"]:
                    self._deactivate(wl)

        # High
        if v > th["critical"]:
            self._activate(wh, "critical")
        elif v > th["warning"]:
            self._activate(wh, "warning")
        else:
            if wh.active and not wh.latched:
                clear_thr = th["critical"] if wh.level == "critical" else th["warning"]
                if v <= clear_thr - th["hysteresis"]:
                    self._deactivate(wh)

    # --- TEMP_HIGH ------------------------------------------------------
    def _eval_temp(self, rec: SignalRecord | None) -> None:
        if rec is None or rec.status in ("STALE",):
            return
        t = self._thr["engine_temp"]
        v = rec.value
        w = self._warnings["TEMP_HIGH"]

        if v > t["critical"]:
            self._activate(w, "critical")
        elif v > t["warning"]:
            self._activate(w, "warning")
        else:
            if w.active and not w.latched:
                clear_thr = t["critical"] if w.level == "critical" else t["warning"]
                if v <= clear_thr - t["hysteresis"]:
                    self._deactivate(w)

    # --- OVERSPEED ------------------------------------------------------
    def _eval_speed(self, rec: SignalRecord | None) -> None:
        if rec is None or rec.status in ("STALE",):
            return
        t = self._thr["overspeed"]
        v = rec.value
        w = self._warnings["OVERSPEED"]

        if v > t["limit"]:
            self._activate(w, "warning")
        else:
            if w.active and not w.latched:
                if v <= t["limit"] - t["hysteresis"]:
                    self._deactivate(w)

    # --- SENSOR_FAULT ---------------------------------------------------
    def _eval_sensor_fault(self, snapshot: dict[str, SignalRecord]) -> None:
        w = self._warnings["SENSOR_FAULT"]
        fuel = snapshot.get("fuel")
        battery = snapshot.get("battery")
        any_fault = (
            (fuel is not None and fuel.status == "FAULT") or
            (battery is not None and battery.status == "FAULT")
        )
        if any_fault:
            self._activate(w, "critical")
        else:
            # Auto-clear sensor fault (no hysteresis, no latch)
            if w.active:
                w.active = False
                w.latched = False
                w.level = "critical"

    # --- helpers --------------------------------------------------------
    def _activate(self, w: Warning, level: str) -> None:
        w.active = True
        w.level = level
        if level == "critical":
            w.latched = True

    def _deactivate(self, w: Warning) -> None:
        w.active = False
        w.latched = False
