"""Shared SignalRecord dataclass — the universal data type across all modules."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class SignalRecord:
    name: str           # e.g. "fuel", "speed", "battery"
    value: float        # engineering units
    unit: str           # "%", "km/h", "V", "RPM", "°C"
    status: str         # "LIVE" | "SIMULATED" | "STALE" | "FAULT" | "DEMO"
    source: str         # "adc" | "sim" | "demo" | "nav"
    timestamp: float = field(default_factory=time.monotonic)
