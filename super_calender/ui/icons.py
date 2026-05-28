"""Application icon helpers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QIcon


def app_icon_path() -> Path:
    return Path(__file__).parent / "resources" / "icons" / "app.ico"


def load_app_icon() -> QIcon:
    icon = QIcon(str(app_icon_path()))
    if icon.isNull():
        icon = QIcon(str(Path(__file__).parent / "resources" / "icons" / "app.svg"))
    return icon
