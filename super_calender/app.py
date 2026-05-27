from PySide6.QtWidgets import QApplication
from pathlib import Path

from super_calender.database.schema import init_db
from super_calender.utils.i18n import I18n
from super_calender.utils.config import AppConfig
from super_calender.ui.main_window import MainWindow


class SuperCalenderApp:
    """Application bootstrap: init DB, config, i18n, then launch main window."""

    def __init__(self):
        self.config = AppConfig()
        self._init_i18n()
        self._init_db()
        self._init_default_config()

        self.main_window = MainWindow(self.config)
        self.main_window.show()

    def _init_i18n(self) -> None:
        lang = self.config.get("language", "zh_CN")
        resources_dir = Path(__file__).parent / "ui" / "resources" / "i18n"
        I18n.init(lang, resources_dir)

    def _init_db(self) -> None:
        init_db()

    def _init_default_config(self) -> None:
        defaults = {
            "language": "zh_CN",
            "wio_period": "monthly",
            "wio_min_office_days": "12",
            "wio_target_rate_weekly": "40",
            "wio_target_rate_monthly": "40",
            "wio_target_rate_yearly": "40",
            "wio_target_rate_sprint": "40",
            "wio_daily_hours_threshold": "4.0",
            "wifi_rules": "[]",
        }
        for key, value in defaults.items():
            if self.config.get(key) is None:
                self.config.set(key, value)


def run() -> int:
    app = QApplication([])
    app.setApplicationName("SuperCalender")
    app.setOrganizationName("SuperCalender")

    _app = SuperCalenderApp()
    return app.exec()
