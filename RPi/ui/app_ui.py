import signal
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase

from data_service import DataService
from .dashboard import Dashboard

class AppUI:
    """Application instance. It handles all ui states, as well as uses """
    def __init__(self, sys_argv: list[str], data_svc: DataService):
        self.app = QApplication(sys_argv)
        self.app.setApplicationName("CarSight")
        self.font_families = self.setup_fonts()
        self.data_service = data_svc
        self.dashboard = Dashboard(
            data_svc=data_svc,
            ui_refresh_time=100,
            columns=2,
            fonts=self.font_families
        )

        
        self.dashboard.resize(720, 480)

        self.app.aboutToQuit.connect(self.data_service.stop)

        # Allow Ctrl+C in the terminal to quit the Qt event loop cleanly
        signal.signal(signal.SIGINT, lambda *_: self.app.quit())

    def setup_fonts(self) -> dict:
        ### Orbitron
        Orbitron_path = Path(__file__).parent.parent / "assets" / "fonts" / "Orbitron-VariableFont_wght.ttf"
        Orbitron_id = QFontDatabase.addApplicationFont(str(Orbitron_path))
        if Orbitron_id == -1:
            raise FileNotFoundError(f"Failed to load font: {Orbitron_path}")

        ORBITRON = QFontDatabase.applicationFontFamilies(Orbitron_id)[0]
        return {
            "orbitron": ORBITRON
        }
        
        