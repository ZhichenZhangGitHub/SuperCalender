import json
from pathlib import Path
from typing import Any


class I18n:
    """Singleton internationalization manager."""

    _instance = None
    _lang: str = "zh_CN"
    _translations: dict[str, str] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def init(cls, lang: str = "zh_CN", resources_dir: Path | None = None) -> None:
        cls._lang = lang
        if resources_dir is None:
            resources_dir = Path(__file__).parent.parent / "ui" / "resources" / "i18n"
        file_path = Path(resources_dir) / f"{lang}.json"
        if file_path.exists():
            with open(file_path, "r", encoding="utf-8") as f:
                cls._translations = json.load(f)

    @classmethod
    def t(cls, key: str, **kwargs: Any) -> str:
        text = cls._translations.get(key, key)
        if kwargs:
            try:
                text = text.format(**kwargs)
            except KeyError:
                pass
        return text

    @classmethod
    def set_language(cls, lang: str, resources_dir: Path | None = None) -> None:
        cls.init(lang, resources_dir)
