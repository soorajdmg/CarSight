"""CarSight backend entry point.

Starts all services as concurrent asyncio tasks:
  - SensorService  : reads MCP3008 ADC at 20 Hz (or MockAdc on dev machine)
  - VehicleModel   : simulation engine at 20 Hz (runs alongside real sensors)
  - FreshnessMonitor: marks stale signals at 10 Hz
  - WarningManager : subscribes to store, evaluates thresholds
  - WsServer       : WebSocket push to dashboard at 10 Hz
  - GattServer     : BLE GATT notify loop at 5 Hz (Pi only; skipped if no dbus)

Usage (activate venv first):
    python main.py                    # auto-detects Pi vs dev
    python main.py --sim-only         # force simulation even on Pi
    python main.py --no-ble           # skip BLE (useful for Pi without BlueZ setup)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from typing import Any

from config.loader import load_config
from core.state_store import StateStore
from core.freshness_monitor import FreshnessMonitor
from alerting.warning_manager import WarningManager
from comms.ws_server import WsServer
from sim.vehicle_model import VehicleModel
from sim.phone_sim import PhoneSim
from nav.nav_manager import NavManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("carsight")


def _detect_pi() -> bool:
    """Return True when running on a Raspberry Pi."""
    try:
        with open("/proc/device-tree/model") as f:
            return "Raspberry Pi" in f.read()
    except OSError:
        return False


def _make_adc(sim_only: bool, config: dict[str, Any]) -> Any:
    """Return a real MCP3008 or MockAdc depending on platform/flag."""
    if sim_only or not _detect_pi():
        from hal.mock_adc import MockAdc
        log.info("ADC: using MockAdc (simulation / dev mode)")
        return MockAdc()
    try:
        from hal.adc_mcp3008 import AdcMcp3008
        adc = AdcMcp3008(
            bus=config.get("spi", {}).get("bus", 0),
            device=config.get("spi", {}).get("device", 0),
        )
        log.info("ADC: MCP3008 on SPI bus %s device %s", adc._bus, adc._device)
        return adc
    except Exception as exc:
        log.warning("MCP3008 init failed (%s); falling back to MockAdc", exc)
        from hal.mock_adc import MockAdc
        return MockAdc()


async def _run_ble(gatt_server: Any) -> None:
    """Run BLE GATT loop; log and exit task on RuntimeError (no dbus)."""
    try:
        await gatt_server.run()
    except RuntimeError as exc:
        log.warning("BLE disabled: %s", exc)


async def main(sim_only: bool = False, no_ble: bool = False) -> None:
    config = load_config()
    log.info("Config loaded OK")

    # ── Core objects ────────────────────────────────────────────────────────
    store = StateStore()
    wm = WarningManager(store, config)
    nav_manager = NavManager(store)
    ble_state: dict[str, Any] = {"connected": False}

    # ── ADC / sensor service ─────────────────────────────────────────────────
    adc = _make_adc(sim_only, config)

    from sensors.sensor_service import SensorService
    sensor_svc = SensorService(adc, store, config)

    # ── Simulation engine ────────────────────────────────────────────────────
    vehicle_model = VehicleModel(store, config)

    # ── Phone data simulator (nav + music when BLE disconnected) ─────────────
    phone_sim = PhoneSim(store, ble_state)

    # ── Freshness monitor ────────────────────────────────────────────────────
    freshness = FreshnessMonitor(store, config)

    # ── WebSocket server ─────────────────────────────────────────────────────
    ws_server = WsServer(store, wm, config, ble_state=ble_state)

    # ── BLE GATT server ──────────────────────────────────────────────────────
    from comms.ble.gatt_server import GattServer
    gatt_server = GattServer(store, wm, nav_manager, config, ble_state=ble_state)

    log.info(
        "Starting CarSight backend — WS on ws://%s:%s/ws",
        config["server"]["host"],
        config["server"]["port"],
    )

    # ── Launch all tasks ─────────────────────────────────────────────────────
    tasks = [
        asyncio.create_task(sensor_svc.run(),    name="sensor"),
        asyncio.create_task(vehicle_model.run(), name="sim"),
        asyncio.create_task(phone_sim.run(),     name="phone_sim"),
        asyncio.create_task(freshness.run(),     name="freshness"),
        asyncio.create_task(ws_server.run(),     name="ws"),
    ]

    if not no_ble:
        tasks.append(asyncio.create_task(_run_ble(gatt_server), name="ble"))

    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        log.info("Shutdown requested")
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        log.info("All tasks stopped")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CarSight backend")
    parser.add_argument(
        "--sim-only",
        action="store_true",
        help="Force simulation mode (MockAdc) even on Raspberry Pi",
    )
    parser.add_argument(
        "--no-ble",
        action="store_true",
        help="Disable BLE GATT server (useful when BlueZ is not set up)",
    )
    args = parser.parse_args()

    try:
        asyncio.run(main(sim_only=args.sim_only, no_ble=args.no_ble))
    except KeyboardInterrupt:
        sys.exit(0)
