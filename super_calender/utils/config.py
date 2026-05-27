import json
import os
from pathlib import Path
from typing import Any


class AppConfig:
    """Persistent application configuration stored as JSON file."""

    def __init__(self, config_dir: Path | None = None):
        if config_dir is None:
            config_dir = Path(
                os.environ.get("SUPERCALENDER_DATA", str(Path.home() / "SuperCalenderData"))
            )
        config_dir.mkdir(parents=True, exist_ok=True)
        self._config_path = config_dir / "config.json"
        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        if self._config_path.exists():
            with open(self._config_path, "r", encoding="utf-8") as f:
                self._data = json.load(f)

    def _save(self) -> None:
        with open(self._config_path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self._save()

    def all(self) -> dict[str, Any]:
        return dict(self._data)
