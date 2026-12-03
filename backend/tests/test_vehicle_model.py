"""T-03-01 acceptance tests for VehicleModel.

Verifies:
- RPM is consistent with speed and gear table
- Engine temp rises from cold start
- Engine temp stabilises around operating temp after warm-up
- Speed stays within 0–180 km/h
- RPM stays within idle–redline range
- All records tagged SIMULATED
"""

from __future__ import annotations

import time
from typing import Any
from unittest.mock import MagicMock

import pytest

from sim.vehicle_model import VehicleModel, _rpm_for_speed, _gear_for_speed


_CFG: dict[str, Any] = {"rates": {"sim_hz": 20}}


def _make_model() -> tuple[VehicleModel, list[Any]]:
    published: list[Any] = []
    store = MagicMock()
    store.update.side_effect = published.append
    model = VehicleModel(store, _CFG)
    return model, published


# ---------------------------------------------------------------------------
# RPM / gear table unit tests
# ---------------------------------------------------------------------------
def test_idle_at_zero_speed() -> None:
    assert _rpm_for_speed(0.0) == 800.0


def test_rpm_increases_with_speed() -> None:
    r1 = _rpm_for_speed(10.0)
    r2 = _rpm_for_speed(50.0)
    r3 = _rpm_for_speed(120.0)
    assert r1 < r2 < r3


def test_rpm_does_not_exceed_redline() -> None:
    for spd in range(0, 185, 5):
        rpm = _rpm_for_speed(float(spd))
        assert rpm <= 7500.0, f"RPM {rpm} exceeds redline at {spd} km/h"


def test_rpm_does_not_drop_below_idle() -> None:
    for spd in range(0, 185, 5):
        rpm = _rpm_for_speed(float(spd))
        assert rpm >= 800.0, f"RPM {rpm} below idle at {spd} km/h"


def test_gear_1_at_low_speed() -> None:
    assert _gear_for_speed(10.0) == 1


def test_gear_6_at_high_speed() -> None:
    assert _gear_for_speed(170.0) == 6


# ---------------------------------------------------------------------------
# VehicleModel.step() — single step
# ---------------------------------------------------------------------------
def test_step_publishes_three_records() -> None:
    model, published = _make_model()
    model.step()
    names = {r.name for r in published}
    assert names == {"speed", "rpm", "engine_temp"}


def test_step_records_tagged_simulated() -> None:
    model, published = _make_model()
    model.step()
    for rec in published:
        assert rec.status == "SIMULATED"
        assert rec.source == "sim"


def test_step_speed_in_range() -> None:
    model, published = _make_model()
    for _ in range(20):
        published.clear()
        model.step()
    speed_rec = next(r for r in published if r.name == "speed")
    assert 0.0 <= speed_rec.value <= 180.0


def test_step_rpm_consistent_with_speed() -> None:
    model, published = _make_model()
    model.step()
    speed = next(r for r in published if r.name == "speed").value
    rpm = next(r for r in published if r.name == "rpm").value
    expected_rpm = _rpm_for_speed(speed)
    # RPM should be close to gear-table value (within floating-point rounding)
    assert abs(rpm - expected_rpm) <= 1.0


def test_cold_start_temp_is_low() -> None:
    model, published = _make_model()
    model.step()
    temp = next(r for r in published if r.name == "engine_temp").value
    # Cold start: temp should be near _COLD_TEMP (20 °C), certainly below 60 °C
    assert temp < 60.0


def test_temp_rises_over_simulated_time() -> None:
    """Monkeypatch start_time to simulate warm-up."""
    model, published = _make_model()

    # Step at t=0
    model.step()
    temp_cold = next(r for r in published if r.name == "engine_temp").value

    # Simulate t=60 s into warm-up (should be ~halfway)
    published.clear()
    model._start_time = time.monotonic() - 60.0
    model.step()
    temp_warm = next(r for r in published if r.name == "engine_temp").value

    assert temp_warm > temp_cold


def test_temp_stabilises_after_warmup() -> None:
    model, published = _make_model()
    # Simulate t > 120 s (past warm-up)
    model._start_time = time.monotonic() - 130.0
    model.step()
    temp = next(r for r in published if r.name == "engine_temp").value
    assert 80.0 <= temp <= 100.0  # near operating temp (90 ± 10 °C)
