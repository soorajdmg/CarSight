"""PhoneSim — simulates the Android phone data feed when no BLE device is connected.

Runs as a periodic asyncio task (1 Hz).  When ``ble_state["connected"]`` is True the
task yields without touching the store, so real phone data always wins.

Two streams are simulated:

Navigation
  A fixed scripted route loops forever.  Each step has a manoeuvre, a starting
  distance in metres, and a street name.  The countdown decreases by the current
  speed each second (read from the store).  When the distance reaches zero the
  next step begins.  The ``nav`` signal in the store is set exactly as
  NavManager would set it: a dict stored as the SignalRecord value.

Music
  A short playlist cycles automatically.  Track position advances by 1 s each
  tick.  When the position reaches the duration the next track starts.
  Media state is stored as a dict under the key ``"media"`` in the store.
  ws_server.build_state_message reads that key and includes it in every
  WebSocket frame.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from core.signal_record import SignalRecord
from core.state_store import StateStore

# ── Scripted nav route ────────────────────────────────────────────────────────
# Each entry: (manoeuvre_code, start_distance_m, street_name)
# Manoeuvre codes match the BLE nav write spec (context.md §12):
#   0=clear  1=straight  2=left  3=right  4=slight-left  5=slight-right
#   6=U-turn  7=roundabout  8=arrive

_ROUTE: list[tuple[str, int, str]] = [
    ("straight",     800, "Outer Ring Road"),
    ("slight-right", 400, "Outer Ring Road"),
    ("right",        300, "Whitefield Main Rd"),
    ("straight",     600, "Whitefield Main Rd"),
    ("roundabout",   200, "ITPL Junction"),
    ("straight",     500, "ITPL Main Road"),
    ("left",         250, "Prestige Tech Park Rd"),
    ("straight",     150, "Prestige Tech Park Rd"),
    ("arrive",        50, "Prestige Technostar"),
    # loop restarts at index 0 after arrive
]

# ── Playlist ──────────────────────────────────────────────────────────────────
# Fields: (title, artist, album, duration_sec)

_PLAYLIST: list[tuple[str, str, str, int]] = [
    ("Blinding Lights",   "The Weeknd",        "After Hours",           200),
    ("Levitating",        "Dua Lipa",           "Future Nostalgia",      203),
    ("Stay",              "The Kid LAROI",       "F*CK LOVE 3",           141),
    ("Heat Waves",        "Glass Animals",       "Dreamland",             238),
    ("As It Was",         "Harry Styles",        "Harry's House",         167),
    ("Cruel Summer",      "Taylor Swift",        "Lover",                 178),
    ("Peaches",           "Justin Bieber",       "Justice",               198),
    ("good 4 u",          "Olivia Rodrigo",      "SOUR",                  178),
    ("Industry Baby",     "Lil Nas X",           "Montero",               212),
    ("Shivers",           "Ed Sheeran",          "=",                     207),
]


class PhoneSim:
    """Simulates phone-sourced nav and music when BLE is not connected."""

    def __init__(self, store: StateStore, ble_state: dict[str, Any]) -> None:
        self._store = store
        self._ble_state = ble_state

        # Nav state
        self._route_idx: int = 0
        self._distance_remaining: float = float(_ROUTE[0][1])

        # Music state
        self._track_idx: int = 0
        self._position_sec: float = 0.0
        self._playing: bool = True

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _current_speed_kmh(self) -> float:
        """Read simulated speed from the store; fall back to 50 km/h."""
        rec = self._store.get("speed")
        if rec and rec.status in ("LIVE", "SIMULATED", "DEMO"):
            return max(0.0, float(rec.value))
        return 50.0

    def _step_nav(self, dt: float) -> None:
        """Advance the nav simulation by dt seconds."""
        speed_ms = self._current_speed_kmh() / 3.6
        self._distance_remaining -= speed_ms * dt
        if self._distance_remaining <= 0:
            # Advance to next step, loop at end
            self._route_idx = (self._route_idx + 1) % len(_ROUTE)
            self._distance_remaining = float(_ROUTE[self._route_idx][1])

        manoeuvre, _, street = _ROUTE[self._route_idx]
        nav_value: dict[str, Any] = {
            "manoeuvre": manoeuvre,
            "distance_m": max(0, int(self._distance_remaining)),
            "street": street,
        }
        self._store.update(SignalRecord(
            name="nav",
            value=nav_value,  # type: ignore[arg-type]
            unit="",
            status="SIMULATED",
            source="sim",
            timestamp=time.monotonic(),
        ))

    def _step_music(self, dt: float) -> None:
        """Advance the music simulation by dt seconds."""
        title, artist, album, duration = _PLAYLIST[self._track_idx]
        if self._playing:
            self._position_sec += dt

        if self._position_sec >= duration:
            # Next track
            self._track_idx = (self._track_idx + 1) % len(_PLAYLIST)
            self._position_sec = 0.0
            title, artist, album, duration = _PLAYLIST[self._track_idx]

        media_value: dict[str, Any] = {
            "title": title,
            "artist": artist,
            "album": album,
            "positionSec": int(self._position_sec),
            "durationSec": duration,
            "playing": self._playing,
            "artworkUrl": None,
        }
        self._store.update(SignalRecord(
            name="media",
            value=media_value,  # type: ignore[arg-type]
            unit="",
            status="SIMULATED",
            source="sim",
            timestamp=time.monotonic(),
        ))

    def _clear_sim_data(self) -> None:
        """Remove simulated nav/media when BLE connects (real data takes over)."""
        now = time.monotonic()
        nav_rec = self._store.get("nav")
        if nav_rec and nav_rec.source == "sim":
            self._store.update(SignalRecord(
                name="nav", value={}, unit="", status="STALE",
                source="sim", timestamp=now,
            ))
        media_rec = self._store.get("media")
        if media_rec and media_rec.source == "sim":
            self._store.update(SignalRecord(
                name="media", value={}, unit="", status="STALE",
                source="sim", timestamp=now,
            ))

    # ── Public task ──────────────────────────────────────────────────────────

    async def run(self) -> None:
        """Periodic 1 Hz task; runs until cancelled."""
        dt = 1.0

        # Publish initial state immediately so the dashboard never sees an
        # empty nav/music panel on first connect.
        if not self._ble_state.get("connected", False):
            self._step_nav(0.0)
            self._step_music(0.0)

        last = time.monotonic()
        while True:
            await asyncio.sleep(dt)
            now = time.monotonic()
            elapsed = now - last
            last = now

            if self._ble_state.get("connected", False):
                # Phone is connected — let real data come through
                self._clear_sim_data()
                continue

            self._step_nav(elapsed)
            self._step_music(elapsed)
