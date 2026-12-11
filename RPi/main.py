"""
Startup script.
"""
import sys
from sensor.adc import SensorBoard
from ui.app_ui import AppUI
from data_service import DataService
from ble import BLEThread, GattServer, DataServiceAdapter, WarningManagerStub, NavManagerStub


def main() -> int:
    print("starting")
    sb = SensorBoard(is_mock=True)
    data_svc = DataService(sb)

    # Build BLE object graph
    store   = DataServiceAdapter(data_svc)
    wm      = WarningManagerStub()
    nm      = NavManagerStub()   # nav callbacks wired after AppUI is constructed
    gatt_srv = GattServer(store, wm, nm, notify_hz=5.0)
    ble_thread = BLEThread(gatt_srv)

    app = AppUI(sys.argv, data_svc)

    # Wire nav callbacks now that the UI exists
    # NavManagerStub fires these from the BLE thread;
    # AppUI.on_nav_* dispatch to the Qt main thread safely.
    nm._on_nav_received = app.on_nav_received
    nm._on_nav_cleared  = app.on_nav_cleared

    app.dashboard.show()
    data_svc.start()

    try:
        ble_thread.start()
    except RuntimeError as exc:
        print(f"BLE unavailable: {exc}")

    # Stop BLE thread when Qt app quits (Ctrl+C or window close)
    app.app.aboutToQuit.connect(ble_thread.stop)

    return app.app.exec()

if __name__ == "__main__":
    main()