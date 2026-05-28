from pathlib import Path

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from super_calender.database.schema import init_db
from super_calender.services.wifi_monitor import WifiMonitor
from super_calender.services.wifi_service import WifiPollResult
from super_calender.utils.i18n import I18n
from super_calender.utils.config import AppConfig
from super_calender.ui.icons import load_app_icon
from super_calender.ui.main_window import MainWindow


class SuperCalenderApp:
    """Application bootstrap: init DB, config, i18n, then launch main window."""

    def __init__(self):
        self.config = AppConfig()
        self._init_i18n()
        self._init_db()
        self._init_default_config()

        self.main_window = MainWindow(self.config)
        self._tray_notice_shown = False
        self._init_tray()
        self._init_wifi_monitor()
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

    def _init_tray(self) -> None:
        self.tray_icon: QSystemTrayIcon | None = None
        self.tray_menu: QMenu | None = None

        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        app = QApplication.instance()
        if app is not None:
            app.setQuitOnLastWindowClosed(False)

        self.tray_menu = QMenu(self.main_window)
        self.tray_show_action = QAction(self.main_window)
        self.tray_quit_action = QAction(self.main_window)
        self.tray_show_action.triggered.connect(self._show_main_window)
        self.tray_quit_action.triggered.connect(self._quit_from_tray)

        self.tray_menu.addAction(self.tray_show_action)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction(self.tray_quit_action)

        self.tray_icon = QSystemTrayIcon(load_app_icon(), self.main_window)
        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

        self.main_window.set_close_to_tray(True)
        self.main_window.hidden_to_tray.connect(self._show_tray_notice)
        self.main_window.language_changed.connect(lambda _lang: self._refresh_tray_texts())
        self._refresh_tray_texts()

    def _refresh_tray_texts(self) -> None:
        if not self.tray_icon:
            return
        self.tray_show_action.setText(I18n.t("tray.show"))
        self.tray_quit_action.setText(I18n.t("tray.quit"))
        self.tray_icon.setToolTip(I18n.t("tray.tooltip"))

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_main_window()

    def _show_main_window(self) -> None:
        self.main_window.showNormal()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def _show_tray_notice(self) -> None:
        if not self.tray_icon or self._tray_notice_shown:
            return
        self._tray_notice_shown = True
        self.tray_icon.showMessage(
            I18n.t("tray.minimized_title"),
            I18n.t("tray.minimized_message"),
            QSystemTrayIcon.MessageIcon.Information,
            3000,
        )

    def _quit_from_tray(self) -> None:
        self.wifi_monitor.stop()
        self.main_window.set_close_to_tray(False)
        if self.tray_icon:
            self.tray_icon.hide()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _init_wifi_monitor(self) -> None:
        self.wifi_monitor = WifiMonitor(interval_seconds=60)
        self.wifi_monitor.status_changed.connect(self._on_wifi_status_changed)
        self.wifi_monitor.attendance_changed.connect(self._refresh_attendance_views)

        auto_checkin_page = self.main_window.pages.get(3)
        if auto_checkin_page and hasattr(auto_checkin_page, "settings_changed"):
            auto_checkin_page.settings_changed.connect(
                lambda: self.wifi_monitor.poll_now(count_elapsed=False)
            )

        self.wifi_monitor.start()

    def _on_wifi_status_changed(self, result: WifiPollResult) -> None:
        self.main_window.update_wifi_status(
            result.ssid if result.matched else None,
            result.total_hours,
        )

    def _refresh_attendance_views(self) -> None:
        for index in (0, 2):
            page = self.main_window.pages.get(index)
            if page and hasattr(page, "refresh"):
                page.refresh()


def run() -> int:
    app = QApplication([])
    app.setApplicationName("SuperCalender")
    app.setOrganizationName("SuperCalender")
    app.setWindowIcon(load_app_icon())

    _app = SuperCalenderApp()
    return app.exec()
