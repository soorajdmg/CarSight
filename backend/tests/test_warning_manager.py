"""T-05-01 acceptance tests for WarningManager.

Covers all 5 warning types with and without hysteresis, plus latching.
"""

from __future__ import annotations

import time
from typing import Any

from core.signal_record import SignalRecord
from core.state_store import StateStore
from alerting.warning_manager import WarningManager


_CFG: dict[str, Any] = {
    "thresholds": {
        "fuel":        {"warning": 15.0, "critical": 5.0,  "hysteresis": 2.0},
        "battery_low": {"warning": 11.8, "critical": 11.0, "hysteresis": 0.2},
        "battery_high":{"warning": 14.8, "critical": 15.2, "hysteresis": 0.2},
        "engine_temp": {"warning": 105.0,"critical": 115.0,"hysteresis": 3.0},
        "overspeed":   {"limit":   80.0, "hysteresis": 3.0},
    },
}


def _store_with_wm() -> tuple[StateStore, WarningManager]:
    store = StateStore()
    wm = WarningManager(store, _CFG)
    return store, wm


def _rec(name: str, value: float, status: str = "LIVE", source: str = "adc") -> SignalRecord:
    return SignalRecord(
        name=name, value=value, unit="", status=status,
        source=source, timestamp=time.monotonic(),
    )


# ---------------------------------------------------------------------------
# FUEL_LOW
# ---------------------------------------------------------------------------
def test_fuel_warning_fires_at_threshold() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 14.0))  # ≤ 15% → warning
    ids = {w.id for w in wm.active_warnings()}
    assert "FUEL_LOW" in ids


def test_fuel_critical_fires_at_threshold() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 4.0))  # ≤ 5% → critical
    w = next(w for w in wm.active_warnings() if w.id == "FUEL_LOW")
    assert w.level == "critical"


def test_fuel_warning_clears_above_hysteresis() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 14.0))  # trigger warning
    assert any(w.id == "FUEL_LOW" for w in wm.active_warnings())
    store.update(_rec("fuel", 15.5))  # 15 + 2 - 1.5 = not enough
    assert any(w.id == "FUEL_LOW" for w in wm.active_warnings())  # still active
    store.update(_rec("fuel", 17.5))  # ≥ 15 + 2 = 17 → clears
    assert not any(w.id == "FUEL_LOW" for w in wm.active_warnings())


def test_fuel_no_flicker_below_hysteresis() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 14.0))  # warning
    store.update(_rec("fuel", 15.5))  # just above threshold, below hyst → still active
    assert any(w.id == "FUEL_LOW" for w in wm.active_warnings())


def test_fuel_critical_latches() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 4.0))  # critical + latched
    w = next(w for w in wm.active_warnings() if w.id == "FUEL_LOW")
    assert w.latched is True
    store.update(_rec("fuel", 90.0))  # value recovers
    # Still active because latched
    assert any(w.id == "FUEL_LOW" for w in wm.active_warnings())


def test_fuel_critical_clears_after_ack() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 4.0))
    store.update(_rec("fuel", 90.0))  # value recovers but latched
    wm.ack_warning("FUEL_LOW")
    assert not any(w.id == "FUEL_LOW" for w in wm.active_warnings())


# ---------------------------------------------------------------------------
# BATT_LOW
# ---------------------------------------------------------------------------
def test_batt_low_warning_fires() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("battery", 11.5))
    assert any(w.id == "BATT_LOW" for w in wm.active_warnings())


def test_batt_low_critical_fires() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("battery", 10.5))
    w = next(w for w in wm.active_warnings() if w.id == "BATT_LOW")
    assert w.level == "critical"


def test_batt_low_clears_with_hysteresis() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("battery", 11.5))  # trigger warning (< 11.8)
    store.update(_rec("battery", 11.9))  # 11.8 + 0.2 = 12.0 — still below hyst → still active
    assert any(w.id == "BATT_LOW" for w in wm.active_warnings())
    store.update(_rec("battery", 12.1))  # ≥ 12.0 → clears
    assert not any(w.id == "BATT_LOW" for w in wm.active_warnings())


# ---------------------------------------------------------------------------
# BATT_HIGH
# ---------------------------------------------------------------------------
def test_batt_high_warning_fires() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("battery", 15.0))
    assert any(w.id == "BATT_HIGH" for w in wm.active_warnings())


def test_batt_high_critical_fires() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("battery", 15.5))
    w = next(w for w in wm.active_warnings() if w.id == "BATT_HIGH")
    assert w.level == "critical"


def test_batt_high_clears_with_hysteresis() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("battery", 15.0))  # warning (> 14.8)
    store.update(_rec("battery", 14.5))  # 14.8 - 0.2 = 14.6 → clears
    assert not any(w.id == "BATT_HIGH" for w in wm.active_warnings())


# ---------------------------------------------------------------------------
# TEMP_HIGH
# ---------------------------------------------------------------------------
def test_temp_high_warning_fires() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("engine_temp", 110.0, source="sim"))
    assert any(w.id == "TEMP_HIGH" for w in wm.active_warnings())


def test_temp_high_critical_fires() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("engine_temp", 120.0, source="sim"))
    w = next(w for w in wm.active_warnings() if w.id == "TEMP_HIGH")
    assert w.level == "critical"


def test_temp_high_clears_with_hysteresis() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("engine_temp", 110.0, source="sim"))  # warning
    store.update(_rec("engine_temp", 101.0, source="sim"))  # 105 - 3 = 102 → clears
    assert not any(w.id == "TEMP_HIGH" for w in wm.active_warnings())


# ---------------------------------------------------------------------------
# OVERSPEED
# ---------------------------------------------------------------------------
def test_overspeed_fires() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("speed", 85.0, status="SIMULATED", source="sim"))
    assert any(w.id == "OVERSPEED" for w in wm.active_warnings())


def test_overspeed_clears_with_hysteresis() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("speed", 85.0, status="SIMULATED", source="sim"))
    store.update(_rec("speed", 76.0, status="SIMULATED", source="sim"))  # 80-3=77 → clears
    assert not any(w.id == "OVERSPEED" for w in wm.active_warnings())


def test_overspeed_no_flicker() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("speed", 85.0, status="SIMULATED", source="sim"))
    store.update(_rec("speed", 78.0, status="SIMULATED", source="sim"))  # > 77 → still active
    assert any(w.id == "OVERSPEED" for w in wm.active_warnings())


# ---------------------------------------------------------------------------
# SENSOR_FAULT
# ---------------------------------------------------------------------------
def test_sensor_fault_fires_on_fault_status() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 0.0, status="FAULT"))
    assert any(w.id == "SENSOR_FAULT" for w in wm.active_warnings())


def test_sensor_fault_auto_clears_on_recovery() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 0.0, status="FAULT"))
    store.update(_rec("fuel", 50.0, status="LIVE"))  # recovered
    assert not any(w.id == "SENSOR_FAULT" for w in wm.active_warnings())


# ---------------------------------------------------------------------------
# No warnings when all signals normal
# ---------------------------------------------------------------------------
def test_no_warnings_at_nominal_values() -> None:
    store, wm = _store_with_wm()
    store.update(_rec("fuel", 50.0))
    store.update(_rec("battery", 12.6))
    store.update(_rec("engine_temp", 90.0, source="sim"))
    store.update(_rec("speed", 60.0, status="SIMULATED", source="sim"))
    assert wm.active_warnings() == []
