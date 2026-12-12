import signal
from pathlib import Path

from PySide6.QtCore import QMetaObject, Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase

from data_service import DataService
from definitions import FontDB
from .dashboard import Dashboard

dials = {
    "speedometer": "Gaugemain",
    "RPM": "Gaugemain",
    "fuel": "rightside-semicricle",
    "indicator": "left_small",
    "nav": "center-toast",
}

class AppUI:
    """Application instance. It handles all ui states, as well as uses """
    def __init__(self, sys_argv: list[str], data_svc: DataService):
        self.app = QApplication(sys_argv)
        self.app.setApplicationName("CarSight")
        self.font_families = self.setup_fonts()
        self.data_service = data_svc
        self.dashboard = Dashboard(
            data_service=self.data_service,
            ui_refresh_time=100,
            columns=2,
            fonts=self.font_families
        )
        
        self.dashboard.resize(800, 480)

        self.app.aboutToQuit.connect(self.data_service.stop)

        # Allow Ctrl+C in the terminal to quit the Qt event loop cleanly
        signal.signal(signal.SIGINT, lambda *_: self.app.quit())
    def on_nav_received(self, nav) -> None:
        """Thread-safe nav write handler called from the BLE thread.

        Dispatches to the Qt main thread via a queued invocation so that
        Dashboard (a QWidget) is only touched from the main thread.
        """
        QMetaObject.invokeMethod(
            self.dashboard,
            "_on_nav_received",
            Qt.ConnectionType.QueuedConnection,
        )

    def on_nav_cleared(self) -> None:
        """Thread-safe nav clear handler called from the BLE thread."""
        QMetaObject.invokeMethod(
            self.dashboard,
            "_on_nav_cleared",
            Qt.ConnectionType.QueuedConnection,
        )
    
    def setup_fonts(self) -> FontDB:
        ### Orbitron
        Dial_numeric_path = Path(__file__).parent.parent / "assets" / "fonts" / "ScienceGothic-VariableFont.ttf"
        Dial_numeric_id = QFontDatabase.addApplicationFont(str(Dial_numeric_path))
        if Dial_numeric_id == -1:
            raise FileNotFoundError(f"Failed to load font: {Dial_numeric_path}")

        dial_numeric_font = QFontDatabase.applicationFontFamilies(Dial_numeric_id)[0]
        return FontDB(
            dial_numeric_font=dial_numeric_font
        )