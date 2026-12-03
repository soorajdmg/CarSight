"""Simulation engine: generates speed, RPM, engine temp at 20 Hz.

All signals are tagged SIMULATED.

Gear table (speed km/h → RPM multiplier):
  Gear 1: 0–20 km/h
  Gear 2: 20–40 km/h
  Gear 3: 40–65 km/h
  Gear 4: 65–100 km/h
  Gear 5: 100–140 km/h
  Gear 6: 140+ km/h

RPM = speed_in_gear_km_h * gear_ratio_rpm_per_kmh
Idle RPM = 800 when speed == 0.
Redline = 7500.

Engine temp warm-up: starts at 20 °C, rises toward 90 °C operating temp,
then fluctuates ±5 °C around operating temp.

Speed profile: sinusoidal between 0 and 180 km/h with period 60 s.
"""

from __future__ import annotations

import asyncio
import math
import time
from typing import Any

from core.signal_record import SignalRecord

_IDLE_RPM = 800.0
_REDLINE_RPM = 7500.0
_OPERATING_TEMP = 90.0
_COLD_TEMP = 20.0
_WARM_UP_DURATION_S = 120.0  # seconds to reach operating temp
_SPEED_PERIOD_S = 60.0        # seconds for one full speed oscillation

# Gear table: (max_speed_kmh, rpm_per_kmh)
_GEARS: list[tuple[float, float]] = [
    (20.0,  60.0),   # 1st: 0–20 km/h, 60 RPM per km/h
    (40.0,  40.0),   # 2nd: 20–40 km/h
    (65.0,  30.0),   # 3rd: 40–65 km/h
    (100.0, 22.0),   # 4th: 65–100 km/h
    (140.0, 18.0),   # 5th: 100–140 km/h
    (180.0, 15.0),   # 6th: 140–180 km/h
]


def _rpm_for_speed(speed_kmh: float) -> float:
    """Return RPM consistent with speed, using gear table."""
    if speed_kmh <= 0.0:
        return _IDLE_RPM
    for max_spd, ratio in _GEARS:
        if speed_kmh <= max_spd:
            rpm = speed_kmh * ratio
            return max(_IDLE_RPM, min(_REDLINE_RPM, rpm))
    # Above all gears — top gear
    rpm = speed_kmh * _GEARS[-1][1]
    return min(_REDLINE_RPM, rpm)


def _gear_for_speed(speed_kmh: float) -> int:
    """Return 1-based gear index for the given speed."""
    if speed_kmh <= 0.0:
        return 1
    for idx, (max_spd, _) in enumerate(_GEARS):
        if speed_kmh <= max_spd:
            return idx + 1
    return len(_GEARS)


class VehicleModel:
    """Generates simulated vehicle signals and publishes to state_store."""

    def __init__(self, state_store: Any, config: dict[str, Any]) -> None:
        self._store = state_store
        self._rate: float = config["rates"]["sim_hz"]
        self._start_time: float = time.monotonic()

    def _elapsed(self) -> float:
        return time.monotonic() - self._start_time

    def _speed(self, t: float) -> float:
        """Sinusoidal speed 0–180 km/h with period _SPEED_PERIOD_S."""
        return 90.0 * (1.0 - math.cos(2 * math.pi * t / _SPEED_PERIOD_S))

    def _engine_temp(self, t: float) -> float:
        """Warm-up curve from cold to operating temp, then slight fluctuation."""
        if t >= _WARM_UP_DURATION_S:
            # Settled: oscillate ±3 °C around operating temp
            return _OPERATING_TEMP + 3.0 * math.sin(2 * math.pi * t / 30.0)
        # Linear ramp from cold to operating
        progress = t / _WARM_UP_DURATION_S
        base = _COLD_TEMP + (_OPERATING_TEMP - _COLD_TEMP) * progress
        return base

    def step(self) -> dict[str, SignalRecord]:
        """Compute one simulation step and push records to state_store.

        Returns the dict of records published (for testing).
        """
        t = self._elapsed()
        speed = round(self._speed(t), 1)
        rpm = round(_rpm_for_speed(speed), 0)
        temp = round(self._engine_temp(t), 1)
        now = time.monotonic()

        records = {
            "speed": SignalRecord(
                name="speed", value=speed, unit="km/h",
                status="SIMULATED", source="sim", timestamp=now,
            ),
            "rpm": SignalRecord(
                name="rpm", value=rpm, unit="RPM",
                status="SIMULATED", source="sim", timestamp=now,
            ),
            "engine_temp": SignalRecord(
                name="engine_temp", value=temp, unit="°C",
                status="SIMULATED", source="sim", timestamp=now,
            ),
        }
        for rec in records.values():
            self._store.update(rec)
        return records

    async def run(self) -> None:
        """Periodic task at sim_hz; runs until cancelled."""
        interval = 1.0 / self._rate
        while True:
            self.step()
            await asyncio.sleep(interval)
