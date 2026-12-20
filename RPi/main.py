"""
Application entry point and lifecycle manager.
"""
import sys
import asyncio

from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from ui.app_ui import AppUI
from data_service import DashboardItems, DataService
from ble import BLEServer
from log import *

async def cleanup(
    ble_server: BLEServer,
    ble_server_task,
    data_service: DataService
    ):
    warn("Application shutdown initiated", "main")

    try:
        await ble_server.stop()
    except Exception as exc:
        exception(f"BLE shutdown failed: {exc}", "main")

    try:
        #  Wait for the BLE task to finish
        await ble_server_task
    except asyncio.CancelledError:
        warn("BLE task cancelled", "main")
    except Exception as exc:
        exception(f"BLE task failed: {exc}", "main")

    try:
        data_service.stop()
    except Exception as exc:
        exception(f"DataService shutdown failed: {exc}", "main")

    info("All services stopped", "main")


async def main(qapp: QApplication):
    info("Starting", "main")
    qapp.setQuitOnLastWindowClosed(False)

    close_event = asyncio.Event()

    board = DashboardItems()
    data_service = DataService(board)

    app_ui = AppUI(data_service)

    app_ui.dashboard.attach_close_evt(close_event.set)
    app_ui.dashboard.show()
    data_service.start()

    server = BLEServer(
        data_service=data_service,
        poll_interval=0.1
    )

    server_task = asyncio.create_task(server.start(), name="BLE_server")

    try:
        await close_event.wait()

    finally:
        await cleanup(server, server_task, data_service)

        app_ui.dashboard.allow_close()
        app_ui.dashboard.close()

        info("App has shutdown", "main")


if __name__ == "__main__":
    qapp = QApplication(sys.argv)
    loop = QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    with loop:
        loop.run_until_complete(main(qapp))
