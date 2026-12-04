"""Freshness monitor — marks signals STALE when their timestamp is too old.

Runs at freshness_hz (10 Hz); for each signal in the store, checks
  now - record.timestamp > timeout_ms / 1000.
If stale, it re-publishes the record with status="STALE" and value unchanged.

Timeouts come from settings.yaml § timeouts:
  adc_freshness_ms  — fuel, battery
  sim_freshness_ms  — speed, rpm, engine_temp
  nav_freshness_ms  — nav

Usage:
    monitor = FreshnessMonitor(state_store, config)
    await monitor.run()   # runs until cancelled
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from typing import Any

from core.signal_record import SignalRecord
from core.state_store import StateStore

# Maps signal name → config key for timeout
_TIMEOUT_MAP: dict[str, str] = {
    "fuel":        "adc_freshness_ms",
    "battery":     "adc_freshness_ms",
    "speed":       "sim_freshness_ms",
    "rpm":         "sim_freshness_ms",
    "engine_temp": "sim_freshness_ms",
    "nav":         "nav_freshness_ms",
    "media":       "nav_freshness_ms",  # phone-sourced; same 30 s window as nav
}

_DEFAULT_TIMEOUT_KEY = "sim_freshness_ms"


class FreshnessMonitor:
    """Periodically checks all signals and marks stale ones."""

    def __init__(self, store: StateStore, config: dict[str, Any]) -> None:
        self._store = store
        self._timeouts = config["timeouts"]
        self._rate: float = config["rates"]["freshness_hz"]

    def _timeout_s(self, name: str) -> float:
        key = _TIMEOUT_MAP.get(name, _DEFAULT_TIMEOUT_KEY)
        return self._timeouts[key] / 1000.0

    def check_now(self, now: float | None = None) -> list[SignalRecord]:
        """Check all signals; mark stale ones. Returns list of staled records."""
        if now is None:
            now = time.monotonic()
        staled: list[SignalRecord] = []
        for name, record in self._store.snapshot().items():
            if record.status in ("STALE", "FAULT"):
                # Already stale/faulted — don't double-mark
                continue
            timeout = self._timeout_s(name)
            if now - record.timestamp > timeout:
                stale_rec = replace(record, status="STALE", timestamp=now)
                self._store.update(stale_rec)
                staled.append(stale_rec)
        return staled

    async def run(self) -> None:
        """Periodic task at freshness_hz; runs until cancelled."""
        interval = 1.0 / self._rate
        while True:
            self.check_now()
            await asyncio.sleep(interval)
