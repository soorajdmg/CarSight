"""Navigation manager — receives validated NavInstruction from GATT server,
publishes to state_store.

The nav SignalRecord.value is a dict with the manoeuvre data so ws_server
can pass it through to the dashboard.
"""

from __future__ import annotations

import time
from typing import Any

from comms.ble.codec import NavInstruction
from core.signal_record import SignalRecord
from core.state_store import StateStore

_MANOEUVRE_NAMES = {
    0: "clear",
    1: "straight",
    2: "left",
    3: "right",
    4: "slight-left",
    5: "slight-right",
    6: "U-turn",
    7: "roundabout",
    8: "arrive",
}


class NavManager:
    def __init__(self, store: StateStore) -> None:
        self._store = store

    def apply(self, nav: NavInstruction) -> None:
        """Publish navigation instruction to state_store."""
        manoeuvre_name = _MANOEUVRE_NAMES.get(nav.manoeuvre, "unknown")
        value: Any = {
            "manoeuvre": manoeuvre_name,
            "distance_m": nav.distance_m,
            "street": nav.street_name,
        }
        rec = SignalRecord(
            name="nav",
            value=value,
            unit="",
            status="LIVE",
            source="nav",
            timestamp=time.monotonic(),
        )
        self._store.update(rec)

    def clear(self) -> None:
        """Clear navigation instruction (e.g. on BLE disconnect)."""
        rec = SignalRecord(
            name="nav",
            value={"manoeuvre": "clear", "distance_m": 0, "street": ""},
            unit="",
            status="STALE",
            source="nav",
            timestamp=time.monotonic(),
        )
        self._store.update(rec)
