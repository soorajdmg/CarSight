"""Sensor service: samples MCP3008 at 20 Hz, filters, calibrates, publishes.

Pipeline per channel (from CONTEXT.md § Filter Pipeline):
  1. Collect raw ADC codes
  2. Median of last 5 samples
  3. 4-sample moving average of median output
  4. Fault band check (3 consecutive out-of-band → FAULT)
  5. Calibration formula → engineering value
  6. Publish SignalRecord to state_store

Fault bands (from CONTEXT.md § ADC Code Bands):
  0–39    → FAULT (broken wire / GND short)
  984–1023 → FAULT (VCC short)
  40–1023  → LIVE (with clamping at 40–84 and 939–983)

Usage:
    service = SensorService(adc, state_store, config)
    await service.run()   # runs until cancelled
"""

from __future__ import annotations

import asyncio
import statistics
import time
from collections import deque
from typing import Any

from core.signal_record import SignalRecord

# Fault band boundaries (inclusive)
_FAULT_LOW_MAX = 39
_FAULT_HIGH_MIN = 984

# Channel config: (signal_name, unit, cal_key)
_CHANNELS: list[tuple[int, str, str, str]] = [
    (0, "fuel", "%", "fuel"),
    (1, "battery", "V", "battery"),
]

_MEDIAN_WINDOW = 5
_MA_WINDOW = 4
_FAULT_CONSEC = 3    # consecutive out-of-band readings before FAULT declared


def _median_filter(window: deque[int]) -> float:
    """Return median of the deque contents."""
    return statistics.median(window)


def _moving_average(window: deque[float]) -> float:
    """Return mean of the deque contents."""
    return sum(window) / len(window)


def _is_out_of_band(code: int) -> bool:
    return code <= _FAULT_LOW_MAX or code >= _FAULT_HIGH_MIN


def _calibrate(code: float, cal: dict[str, Any]) -> float:
    """Apply linear calibration; clamp to [v_min, v_max]."""
    code_min: int = cal["code_min"]
    code_max: int = cal["code_max"]
    v_min: float = cal["v_min"]
    v_max: float = cal["v_max"]
    clamped = max(code_min, min(code_max, code))
    return v_min + (clamped - code_min) / (code_max - code_min) * (v_max - v_min)


class _ChannelState:
    """Per-channel filter + fault state."""

    def __init__(self) -> None:
        self.raw_window: deque[int] = deque(maxlen=_MEDIAN_WINDOW)
        self.median_window: deque[float] = deque(maxlen=_MA_WINDOW)
        self.fault_counter: int = 0
        self.faulted: bool = False

    def push(self, code: int) -> tuple[float, str]:
        """
        Push one raw ADC code.
        Returns (engineering_value, status).
        status is 'LIVE' or 'FAULT'.
        engineering_value is 0.0 when status is FAULT.
        """
        # Fault band check first (before filtering)
        if _is_out_of_band(code):
            self.fault_counter += 1
        else:
            self.fault_counter = 0
            if self.faulted:
                self.faulted = False

        if self.fault_counter >= _FAULT_CONSEC:
            self.faulted = True

        if self.faulted:
            return 0.0, "FAULT"

        # Normal path: add to raw window, compute median
        self.raw_window.append(code)
        if len(self.raw_window) < 1:
            return 0.0, "FAULT"

        med = _median_filter(self.raw_window)
        self.median_window.append(med)
        smoothed = _moving_average(self.median_window)
        return smoothed, "LIVE"


class SensorService:
    """Reads ADC channels at adc_hz, filters, calibrates, publishes to state_store."""

    def __init__(
        self,
        adc: Any,
        state_store: Any,
        config: dict[str, Any],
    ) -> None:
        self._adc = adc
        self._store = state_store
        self._config = config
        self._rate: float = config["rates"]["adc_hz"]
        self._channel_states: dict[int, _ChannelState] = {
            ch: _ChannelState() for ch, *_ in _CHANNELS
        }

    async def run(self) -> None:
        """Periodic task at adc_hz; runs until cancelled."""
        interval = 1.0 / self._rate
        while True:
            self._tick()
            await asyncio.sleep(interval)

    def _tick(self) -> None:
        """Read all channels once and push to state_store."""
        for ch, name, unit, cal_key in _CHANNELS:
            code = self._adc.read_channel(ch)
            ch_state = self._channel_states[ch]
            cal = self._config["calibration"][cal_key]
            smoothed, status = ch_state.push(code)

            value = 0.0 if status == "FAULT" else _calibrate(smoothed, cal)
            record = SignalRecord(
                name=name,
                value=round(value, 3),
                unit=unit,
                status=status,
                source="adc",
                timestamp=time.monotonic(),
            )
            self._store.update(record)
