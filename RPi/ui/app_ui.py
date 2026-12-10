import signal
from PySide6.QtWidgets import QApplication

from data_service import DataService
from .dashboard import Dashboard

class AppUI:
    """Application instance. It handles all ui states, as well as uses """
    def __init__(self, sys_argv: list[str], data_svc: DataService):
        self.app = QApplication(sys_argv)
        self.app.setApplicationName("CarSight")
        self.data_service = data_svc
        self.dashboard = Dashboard(
            data_svc=data_svc,
            ui_refresh_time=100,
            columns=2,
        )
        self.dashboard.resize(720, 480)

        self.app.aboutToQuit.connect(self.data_service.stop)

        # Allow Ctrl+C in the terminal to quit the Qt event loop cleanly
        signal.signal(signal.SIGINT, lambda *_: self.app.quit())
        