"""
Startup script.
"""
import sys
from ui.app_ui import AppUI
from data_service import DashboardItems, DataService


def main() -> int:
    print("starting")
    sb = DashboardItems()
    data_svc = DataService(sb)
    app = AppUI(sys.argv, data_svc)

    app.dashboard.show()
    data_svc.start()
    return app.app.exec()

if __name__ == "__main__":
    main()