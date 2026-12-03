"""T-04-01 acceptance tests for StateStore."""

from __future__ import annotations

import time

import pytest

from core.signal_record import SignalRecord
from core.state_store import StateStore


def _rec(name: str, value: float = 0.0, status: str = "LIVE") -> SignalRecord:
    return SignalRecord(
        name=name, value=value, unit="", status=status,
        source="test", timestamp=time.monotonic(),
    )


def test_update_stores_record() -> None:
    store = StateStore()
    r = _rec("fuel", 42.0)
    store.update(r)
    assert store.get("fuel") is r


def test_get_unknown_key_returns_none() -> None:
    store = StateStore()
    assert store.get("nonexistent") is None


def test_update_replaces_previous() -> None:
    store = StateStore()
    store.update(_rec("fuel", 10.0))
    store.update(_rec("fuel", 20.0))
    assert store.get("fuel").value == 20.0  # type: ignore[union-attr]


def test_subscribe_called_on_update() -> None:
    store = StateStore()
    received: list[SignalRecord] = []
    store.subscribe(received.append)
    r = _rec("speed", 60.0)
    store.update(r)
    assert len(received) == 1
    assert received[0] is r


def test_subscribe_called_with_correct_record() -> None:
    store = StateStore()
    received: list[SignalRecord] = []
    store.subscribe(received.append)
    r1 = _rec("fuel", 30.0)
    r2 = _rec("battery", 12.5)
    store.update(r1)
    store.update(r2)
    assert received[0] is r1
    assert received[1] is r2


def test_multiple_subscribers_all_called() -> None:
    store = StateStore()
    cb1: list[SignalRecord] = []
    cb2: list[SignalRecord] = []
    store.subscribe(cb1.append)
    store.subscribe(cb2.append)
    store.update(_rec("rpm", 3000.0))
    assert len(cb1) == 1
    assert len(cb2) == 1


def test_snapshot_returns_all_signals() -> None:
    store = StateStore()
    store.update(_rec("fuel"))
    store.update(_rec("battery"))
    store.update(_rec("speed"))
    snap = store.snapshot()
    assert set(snap.keys()) == {"fuel", "battery", "speed"}


def test_snapshot_is_copy() -> None:
    store = StateStore()
    store.update(_rec("fuel"))
    snap = store.snapshot()
    snap["fuel"] = _rec("fuel", 999.0)
    assert store.get("fuel").value == 0.0  # type: ignore[union-attr]


def test_len_counts_distinct_signals() -> None:
    store = StateStore()
    assert len(store) == 0
    store.update(_rec("fuel"))
    store.update(_rec("battery"))
    assert len(store) == 2
    store.update(_rec("fuel"))   # update same key
    assert len(store) == 2


@pytest.mark.asyncio
async def test_update_async_stores_record() -> None:
    store = StateStore()
    r = _rec("engine_temp", 90.0)
    await store.update_async(r)
    assert store.get("engine_temp") is r
