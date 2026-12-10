"""
Startup script.
"""
import sys
from sensor.adc import SensorBoard
from ui.app_ui import AppUI
from data_service import DataService


def main() -> int:
    print("starting")
    sb = SensorBoard(is_mock=True)
    data_svc = DataService(sb)
    app = AppUI(sys.argv, data_svc)

    app.dashboard.show()
    data_svc.start()
    return app.app.exec()

if __name__ == "__main__":
    main()