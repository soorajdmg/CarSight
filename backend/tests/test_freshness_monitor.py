"""T-04-02 acceptance tests for FreshnessMonitor.

Key acceptance criterion (from TASKS.md):
  "inject a LIVE record, advance mock clock past timeout, assert status = STALE"
"""

from __future__ import annotations

import time
from typing import Any

from core.freshness_monitor import FreshnessMonitor
from core.signal_record import SignalRecord
from core.state_store import StateStore


_CFG: dict[str, Any] = {
    "rates": {"freshness_hz": 10},
    "timeouts": {
        "adc_freshness_ms": 500,
        "sim_freshness_ms": 500,
        "nav_freshness_ms": 30000,
        "ws_stale_ms": 1000,
    },
}


def _live_rec(name: str, source: str = "adc", ts: float | None = None) -> SignalRecord:
    return SignalRecord(
        name=name, value=42.0, unit="", status="LIVE",
        source=source, timestamp=ts if ts is not None else time.monotonic(),
    )


def _simulated_rec(name: str, ts: float | None = None) -> SignalRecord:
    return SignalRecord(
        name=name, value=60.0, unit="km/h", status="SIMULATED",
        source="sim", timestamp=ts if ts is not None else time.monotonic(),
    )


def test_live_record_within_timeout_stays_live() -> None:
    store = StateStore()
    store.update(_live_rec("fuel"))  # fresh timestamp
    monitor = FreshnessMonitor(store, _CFG)
    staled = monitor.check_now()
    assert staled == []
    assert store.get("fuel").status == "LIVE"  # type: ignore[union-attr]


def test_live_record_past_timeout_becomes_stale() -> None:
    """Core acceptance criterion from T-04-02."""
    store = StateStore()
    old_ts = time.monotonic() - 1.0  # 1 s ago — past 500 ms timeout
    store.update(_live_rec("fuel", ts=old_ts))
    monitor = FreshnessMonitor(store, _CFG)
    staled = monitor.check_now()
    assert len(staled) == 1
    assert staled[0].name == "fuel"
    assert store.get("fuel").status == "STALE"  # type: ignore[union-attr]


def test_stale_value_preserved() -> None:
    store = StateStore()
    old_ts = time.monotonic() - 1.0
    store.update(_live_rec("battery", ts=old_ts))
    monitor = FreshnessMonitor(store, _CFG)
    monitor.check_now()
    rec = store.get("battery")
    assert rec is not None
    assert rec.value == 42.0  # value preserved from original record


def test_already_stale_not_double_marked() -> None:
    store = StateStore()
    store.update(SignalRecord(
        name="fuel", value=0.0, unit="%", status="STALE",
        source="adc", timestamp=time.monotonic() - 2.0,
    ))
    monitor = FreshnessMonitor(store, _CFG)
    staled = monitor.check_now()
    assert staled == []


def test_fault_not_marked_stale() -> None:
    store = StateStore()
    store.update(SignalRecord(
        name="fuel", value=0.0, unit="%", status="FAULT",
        source="adc", timestamp=time.monotonic() - 2.0,
    ))
    monitor = FreshnessMonitor(store, _CFG)
    staled = monitor.check_now()
    assert staled == []


def test_simulated_record_past_timeout_becomes_stale() -> None:
    store = StateStore()
    old_ts = time.monotonic() - 1.0
    store.update(_simulated_rec("speed", ts=old_ts))
    monitor = FreshnessMonitor(store, _CFG)
    staled = monitor.check_now()
    assert any(r.name == "speed" for r in staled)
    assert store.get("speed").status == "STALE"  # type: ignore[union-attr]


def test_nav_has_longer_timeout() -> None:
    """nav timeout is 30 s — a 1-second-old nav record should NOT be stale."""
    store = StateStore()
    store.update(SignalRecord(
        name="nav", value=0.0, unit="", status="LIVE",
        source="nav", timestamp=time.monotonic() - 1.0,
    ))
    monitor = FreshnessMonitor(store, _CFG)
    staled = monitor.check_now()
    assert all(r.name != "nav" for r in staled)
    assert store.get("nav").status == "LIVE"  # type: ignore[union-attr]


def test_multiple_signals_independent_staleness() -> None:
    store = StateStore()
    old_ts = time.monotonic() - 1.0
    fresh_ts = time.monotonic()
    store.update(_live_rec("fuel", ts=old_ts))       # stale
    store.update(_live_rec("battery", ts=fresh_ts))   # fresh
    monitor = FreshnessMonitor(store, _CFG)
    monitor.check_now()
    assert store.get("fuel").status == "STALE"       # type: ignore[union-attr]
    assert store.get("battery").status == "LIVE"     # type: ignore[union-attr]


def test_check_now_uses_provided_clock() -> None:
    store = StateStore()
    ts = 1000.0  # artificial monotonic time
    store.update(SignalRecord(
        name="rpm", value=3000.0, unit="RPM", status="SIMULATED",
        source="sim", timestamp=ts,
    ))
    monitor = FreshnessMonitor(store, _CFG)
    # At ts+0.4 s (< 500 ms timeout) — not stale
    staled = monitor.check_now(now=ts + 0.4)
    assert staled == []
    # At ts+0.6 s (> 500 ms timeout) — stale
    staled = monitor.check_now(now=ts + 0.6)
    assert len(staled) == 1
