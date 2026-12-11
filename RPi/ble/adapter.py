"""DataServiceAdapter — bridges DataService to the codec's store interface.

codec.py encode functions call:
    store.get(name: str)     -> record | None
    store.snapshot()         -> dict[str, record]

where record has  .value (float)  and  .status (str).

This adapter wraps DataService and maps sensor IDs to the named fields
the codec expects.  Sensors that don't exist on this RPi return None;
the codec sets their validity bits to 0 and encodes 0 as the value.

Sensor ID → codec name mapping:
    "fff0"  → "speed"
    "fff1"  → "fuel"
    (none)  → "rpm", "engine_temp", "battery"   (always None)
"""

from __future__ import annotations

from dataclasses import dataclass

from data_service import DataService


@dataclass
class _Record:
    """Duck-typed equivalent of the StateStore SignalRecord, produced by the adapter."""
    name: str
    value: float
    status: str       # SensorStatus.value string: "ok", "value_out_of_bounds", etc.
    timestamp: float  # seconds (converted from timestamp_ns)


class DataServiceAdapter:
    """Wraps DataService and exposes store.get(name) / store.snapshot()
    as expected by codec.py encode functions.
    """

    _ID_TO_NAME: dict[str, str] = {
        "fff0": "speed",
        "fff1": "fuel",
    }
    _NAME_TO_ID: dict[str, str] = {v: k for k, v in _ID_TO_NAME.items()}

    def __init__(self, data_svc: DataService) -> None:
        self._svc = data_svc

    def get(self, name: str) -> _Record | None:
        """Return a _Record for a named sensor, or None if not available.

        Thread-safe: DataService.get_sensor_snapshot() uses a Lock internally.
        Called by codec.py for every encode operation.
        """
        sensor_id = self._NAME_TO_ID.get(name)
        if sensor_id is None:
            return None

        snapshot = self._svc.get_sensor_snapshot()
        reading = snapshot.get(sensor_id)
        if reading is None:
            return None

        return _Record(
            name=name,
            value=reading.value,
            # SensorStatus is a str-Enum; .value gives the lowercase string
            status=reading.status.value,
            timestamp=reading.timestamp_ns / 1_000_000_000.0,
        )

    def snapshot(self) -> dict[str, _Record]:
        """Return all available sensors as a name-keyed dict of _Records."""
        raw = self._svc.get_sensor_snapshot()
        result: dict[str, _Record] = {}
        for sensor_id, reading in raw.items():
            name = self._ID_TO_NAME.get(sensor_id)
            if name is not None:
                result[name] = _Record(
                    name=name,
                    value=reading.value,
                    status=reading.status.value,
                    timestamp=reading.timestamp_ns / 1_000_000_000.0,
                )
        return result
