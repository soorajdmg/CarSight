"""WebSocket server — serves dashboard static files + pushes state at 10 Hz.

Endpoints:
  GET  /          → serves dashboard/dist/ (static files)
  GET  /ws        → WebSocket; sends JSON state at ws_publish_hz (10 Hz)
                     also sends on-change events (warnings, BLE connect)
  WS commands from dashboard:
    { "type": "ack_warning", "id": "FUEL_LOW" }
    { "type": "set_theme",   "theme": "night" }
    { "type": "set_demo",    "active": true }

JSON format per CONTEXT.md § WebSocket Message.

Usage:
    server = WsServer(state_store, warning_manager, config)
    await server.run()
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

try:
    import websockets
    from websockets.legacy.server import WebSocketServerProtocol
    _HAS_WEBSOCKETS = True
except ImportError:  # pragma: no cover
    _HAS_WEBSOCKETS = False

from core.state_store import StateStore
from alerting.warning_manager import WarningManager

_DASHBOARD_DIST = Path(__file__).parent.parent.parent / "dashboard" / "dist"
_SEQ = 0


def _next_seq() -> int:
    global _SEQ
    _SEQ = (_SEQ + 1) % 65536
    return _SEQ


def build_state_message(
    store: StateStore,
    wm: WarningManager,
    ble_connected: bool = False,
    mode: str = "normal",
) -> dict[str, Any]:
    """Build the full state JSON dict (not yet serialised)."""
    snapshot = store.snapshot()
    now_ms = int(time.time() * 1000)

    signals: dict[str, Any] = {}
    for name, rec in snapshot.items():
        if name in ("nav", "media"):
            continue  # nav and media have their own top-level fields
        age_ms = int((time.monotonic() - rec.timestamp) * 1000)
        signals[name] = {
            "v": rec.value,
            "u": rec.unit,
            "st": rec.status,
            "age": max(0, age_ms),
        }

    warnings_list = [
        {"id": w.id, "level": w.level, "latched": w.latched}
        for w in wm.active_warnings()
    ]

    nav_rec = snapshot.get("nav")
    nav: dict[str, Any] | None = None
    if nav_rec and nav_rec.status not in ("STALE",):
        # nav value is stored as a dict (set by nav_manager)
        if isinstance(nav_rec.value, dict):
            nav = nav_rec.value  # type: ignore[assignment]

    media_rec = snapshot.get("media")
    media: dict[str, Any] | None = None
    if media_rec and media_rec.status not in ("STALE",):
        if isinstance(media_rec.value, dict) and media_rec.value.get("title"):
            media = media_rec.value  # type: ignore[assignment]

    return {
        "type": "state",
        "seq": _next_seq(),
        "ts": now_ms,
        "signals": signals,
        "warnings": warnings_list,
        "nav": nav,
        "media": media,
        "ble": {"connected": ble_connected},
        "mode": mode,
    }


class WsServer:
    """Asyncio WebSocket server."""

    def __init__(
        self,
        store: StateStore,
        warning_manager: WarningManager,
        config: dict[str, Any],
        ble_state: dict[str, Any] | None = None,
    ) -> None:
        self._store = store
        self._wm = warning_manager
        self._config = config
        self._rate: float = config["rates"]["ws_publish_hz"]
        self._host: str = config["server"]["host"]
        self._port: int = config["server"]["port"]
        self._ble_state: dict[str, Any] = ble_state or {"connected": False}
        self._mode: str = "normal"
        self._clients: set[Any] = set()

    async def _broadcast(self, message: str) -> None:
        if not self._clients:
            return
        await asyncio.gather(
            *[client.send(message) for client in list(self._clients)],
            return_exceptions=True,
        )

    async def _publish_loop(self) -> None:
        interval = 1.0 / self._rate
        while True:
            msg = build_state_message(
                self._store, self._wm,
                ble_connected=self._ble_state.get("connected", False),
                mode=self._mode,
            )
            await self._broadcast(json.dumps(msg))
            await asyncio.sleep(interval)

    async def _handle_client(self, websocket: Any, path: str = "/") -> None:
        self._clients.add(websocket)
        try:
            # Send current state immediately on connect
            msg = build_state_message(
                self._store, self._wm,
                ble_connected=self._ble_state.get("connected", False),
                mode=self._mode,
            )
            await websocket.send(json.dumps(msg))

            async for raw in websocket:
                try:
                    cmd = json.loads(raw)
                    await self._handle_command(cmd)
                except json.JSONDecodeError:
                    pass
        except Exception:
            pass
        finally:
            self._clients.discard(websocket)

    async def _handle_command(self, cmd: dict[str, Any]) -> None:
        t = cmd.get("type")
        if t == "ack_warning":
            self._wm.ack_warning(cmd.get("id", ""))
        elif t == "set_theme":
            # Theme is a UI concern; store as side-effect note (no-op in backend)
            pass
        elif t == "set_demo":
            self._mode = "demo" if cmd.get("active") else "normal"

    async def run(self) -> None:  # pragma: no cover
        """Start the WebSocket server and publish loop."""
        if not _HAS_WEBSOCKETS:
            raise RuntimeError("websockets library not installed")
        async with websockets.serve(self._handle_client, self._host, self._port):
            await self._publish_loop()
