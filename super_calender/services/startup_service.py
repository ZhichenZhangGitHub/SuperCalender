"""Windows startup registration helpers."""

from __future__ import annotations

import platform
import sys
from pathlib import Path


APP_STARTUP_NAME = "SuperCalender"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def is_startup_supported() -> bool:
    return platform.system() == "Windows"


def get_startup_command() -> str:
    if getattr(sys, "frozen", False):
        return _quote(Path(sys.executable))
    script = Path(sys.argv[0]).resolve()
    return f"{_quote(Path(sys.executable))} {_quote(script)}"


def is_startup_enabled() -> bool:
    if not is_startup_supported():
        return False

    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_STARTUP_NAME)
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> None:
    if not is_startup_supported():
        raise RuntimeError("Startup registration is only supported on Windows.")

    import winreg

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_STARTUP_NAME, 0, winreg.REG_SZ, get_startup_command())
            return
        try:
            winreg.DeleteValue(key, APP_STARTUP_NAME)
        except FileNotFoundError:
            pass


def _quote(path: Path) -> str:
    return f'"{path}"'
