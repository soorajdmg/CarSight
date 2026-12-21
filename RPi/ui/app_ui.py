from pathlib import Path

from PySide6.QtGui import QFontDatabase

from data_service import DataService
from defs import FontDB
from .dashboard import Dashboard
from log import *

class AppUI:
    """Application instance. It handles all ui states, as well as uses """
    def __init__(self, data_svc: DataService):
        self.font_families = self.setup_fonts()
        self.data_service = data_svc
        self.dashboard = Dashboard(
            data_service=self.data_service,
            ui_refresh_time=100,
            columns=2,
            fonts=self.font_families
        )
        
        self.dashboard.resize(800, 480)

        # Allow Ctrl+C in the terminal to quit the Qt event loop cleanly
        info("initialized App UI", __name__)

    def setup_fonts(self) -> FontDB:
        # Prefer a bundled Roboto Regular; fall back to system Arial or the
        # Qt default sans-serif — all are plain, modern and easily readable.
        roboto_path = Path(__file__).parent.parent / "assets" / "fonts" / "Roboto-Regular.ttf"
        font_id = QFontDatabase.addApplicationFont(str(roboto_path))
        if font_id != -1:
            dial_numeric_font = QFontDatabase.applicationFontFamilies(font_id)[0]
        else:
            # Arial is universally available on Linux/Windows/macOS via Qt.
            dial_numeric_font = "Arial"
        info(f"Dashboard font: {dial_numeric_font}", __name__)
        return FontDB(dial_numeric_font=dial_numeric_font)