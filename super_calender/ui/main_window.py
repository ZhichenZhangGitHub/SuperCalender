from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QLabel,
    QButtonGroup,
    QSizePolicy,
    QSpacerItem,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont

from super_calender.utils.i18n import I18n
from super_calender.utils.config import AppConfig
from super_calender.ui.calendar_page import CalendarPage
from super_calender.ui.leave_page import LeavePage
from super_calender.ui.wio_page import WioPage
from super_calender.ui.settings_page import SettingsPage


STYLE_QSS = """
#sidebar {
    background-color: #F0F1F3;
    border-right: 1px solid #DEE2E6;
}

#sidebarTitle {
    color: #212529;
    padding: 4px;
}

#navButton {
    background-color: transparent;
    color: #495057;
    border: none;
    border-radius: 8px;
    padding: 8px 12px;
    text-align: left;
    font-size: 14px;
}

#navButton:hover {
    background-color: #DEE2E6;
    color: #212529;
}

#navButton:checked {
    background-color: #0D6EFD;
    color: #FFFFFF;
    font-weight: bold;
}

#langButton {
    background-color: #DEE2E6;
    color: #495057;
    border: none;
    border-radius: 8px;
    padding: 6px;
    font-size: 12px;
}

#langButton:hover {
    background-color: #CED4DA;
    color: #212529;
}

QStatusBar {
    background-color: #F8F9FA;
    color: #6C757D;
    border-top: 1px solid #DEE2E6;
    padding: 2px 8px;
    font-size: 12px;
}

QMainWindow {
    background-color: #FFFFFF;
}
"""


class MainWindow(QMainWindow):
    """Main application window with sidebar navigation."""

    language_changed = Signal(str)

    SIDEBAR_WIDTH = 180

    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.setWindowTitle(I18n.t("app.title"))
        self.resize(1100, 720)
        self.setMinimumSize(900, 540)
        self.setStyleSheet(STYLE_QSS)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = self._create_sidebar()
        main_layout.addWidget(sidebar)

        # Content pages
        self.stack = QStackedWidget()
        cal_page = CalendarPage()
        leave_page = LeavePage()
        wio_page = WioPage()
        settings_page = SettingsPage(self.config)

        self.pages: dict[int, QWidget] = {
            0: cal_page,
            1: leave_page,
            2: wio_page,
            3: settings_page,
        }
        for idx, page in self.pages.items():
            self.stack.addWidget(page)

        # Wire: leave changes → calendar refresh, and vice versa; also wio
        leave_page.data_changed.connect(cal_page.refresh)
        cal_page.calendar.data_changed.connect(leave_page.refresh)
        cal_page.calendar.data_changed.connect(wio_page.refresh)
        leave_page.data_changed.connect(wio_page.refresh)
        main_layout.addWidget(self.stack, 1)

        # Status bar
        self._create_status_bar()

        # Default page
        self.nav_buttons.button(0).setChecked(True)
        self.stack.setCurrentIndex(0)

        # Signal: language change → refresh UI
        self.language_changed.connect(self._refresh_ui)

    def _create_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(self.SIDEBAR_WIDTH)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(4)

        # Title
        title = QLabel("SuperCalender")
        title.setObjectName("sidebarTitle")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addSpacing(16)

        # Navigation buttons
        self.nav_buttons = QButtonGroup(self)
        self.nav_buttons.setExclusive(True)

        nav_items = [
            ("\u25a0", "nav.calendar"),    # filled square placeholder
            ("\u25b6", "nav.leave"),       # right-pointing triangle
            ("\u25b2", "nav.wio"),         # up-pointing triangle
            ("\u2699", "nav.settings"),    # gear
        ]

        for idx, (icon, key) in enumerate(nav_items):
            btn = QPushButton(f"  {icon}  {I18n.t(key)}")
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(42)
            btn.clicked.connect(lambda checked, i=idx: self._on_nav(i))
            self.nav_buttons.addButton(btn, idx)
            layout.addWidget(btn)

        # Spacer pushes language button to bottom
        layout.addSpacerItem(
            QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

        # Language toggle
        self.lang_btn = QPushButton("EN / \u4e2d")
        self.lang_btn.setObjectName("langButton")
        self.lang_btn.setFixedHeight(36)
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_btn.clicked.connect(self._toggle_language)
        layout.addWidget(self.lang_btn)

        return sidebar

    def _on_nav(self, index: int) -> None:
        self.stack.setCurrentIndex(index)

    def _toggle_language(self) -> None:
        current = I18n._lang
        new_lang = "en_US" if current == "zh_CN" else "zh_CN"
        I18n.set_language(new_lang)
        self.config.set("language", new_lang)
        self.language_changed.emit(new_lang)

    def _refresh_ui(self, lang: str) -> None:
        self.setWindowTitle(I18n.t("app.title"))
        self.lang_btn.setText("EN / \u4e2d" if lang == "zh_CN" else "\u4e2d / EN")

        nav_keys = ["nav.calendar", "nav.leave", "nav.wio", "nav.settings"]
        nav_icons = ["\u25a0", "\u25b6", "\u25b2", "\u2699"]
        for idx, (icon, key) in enumerate(zip(nav_icons, nav_keys)):
            btn = self.nav_buttons.button(idx)
            if btn:
                btn.setText(f"  {icon}  {I18n.t(key)}")

        # Refresh calendar page (index 0)
        cal_page = self.pages.get(0)
        if cal_page and hasattr(cal_page, "on_language_changed"):
            cal_page.on_language_changed(lang)

        # Refresh leave page (index 1)
        leave_page = self.pages.get(1)
        if leave_page and hasattr(leave_page, "on_language_changed"):
            leave_page.on_language_changed(lang)

        # Refresh wio page (index 2)
        wio_page = self.pages.get(2)
        if wio_page and hasattr(wio_page, "on_language_changed"):
            wio_page.on_language_changed(lang)

        # Refresh settings page (index 3)
        settings_page = self.pages.get(3)
        if settings_page and hasattr(settings_page, "on_language_changed"):
            settings_page.on_language_changed(lang)

        self.wifi_label.setText("WiFi: --")

    def _create_status_bar(self) -> None:
        status = QStatusBar()
        self.wifi_label = QLabel("WiFi: --")
        status.addWidget(self.wifi_label)
        self.setStatusBar(status)

    def update_wifi_status(self, ssid: str | None, hours: float) -> None:
        if ssid:
            self.wifi_label.setText(
                I18n.t("status.wifi_connected", ssid=ssid, hours=f"{hours:.1f}")
            )
        else:
            self.wifi_label.setText(I18n.t("status.wifi_disconnected"))
