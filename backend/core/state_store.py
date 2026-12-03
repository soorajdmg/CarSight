"""Central state store — single source of truth for all signals.

Thread-safe (asyncio-based) dict of SignalRecord, keyed by signal name.
Subscribers are called synchronously on update (within the asyncio event loop).

Usage:
    store = StateStore()
    store.subscribe(my_callback)       # callback(record: SignalRecord) -> None
    store.update(record)               # replaces entry, fires all subscribers
    record = store.get("fuel")         # returns SignalRecord or None
    snapshot = store.snapshot()        # returns a copy of the whole dict
"""

from __future__ import annotations

import asyncio
from typing import Callable

from core.signal_record import SignalRecord

Callback = Callable[[SignalRecord], None]


class StateStore:
    """Async-safe signal store with subscriber notification."""

    def __init__(self) -> None:
        self._data: dict[str, SignalRecord] = {}
        self._subscribers: list[Callback] = []
        self._lock = asyncio.Lock()

    def subscribe(self, callback: Callback) -> None:
        """Register a subscriber; called synchronously on every update."""
        self._subscribers.append(callback)

    def update(self, record: SignalRecord) -> None:
        """Replace or insert a signal record and fire all subscribers."""
        self._data[record.name] = record
        for cb in self._subscribers:
            cb(record)

    def get(self, name: str) -> SignalRecord | None:
        """Return the latest record for name, or None if not present."""
        return self._data.get(name)

    def snapshot(self) -> dict[str, SignalRecord]:
        """Return a shallow copy of the full state dict."""
        return dict(self._data)

    async def update_async(self, record: SignalRecord) -> None:
        """Thread-safe version of update — acquires asyncio.Lock first."""
        async with self._lock:
            self.update(record)

    def __len__(self) -> int:
        return len(self._data)
