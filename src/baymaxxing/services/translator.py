"""S3-10 / FR-15 / NFR-09: Bangla/English translation lookup.

Translation strings live in ``baymaxxing/i18n/en.json`` and ``bn.json``
as flat ``"section.key"`` entries. This class is pure Python (no Qt) so
it can be unit tested without a GUI; the GUI layer only asks it for text
and persists the chosen language (see ``gui/main_window.py``).

Fallback rules, in order:
1. the requested language,
2. English,
3. the key itself (so a missing string is visible, never a crash).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Mapping

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "bn")
DEFAULT_LANGUAGE = "en"

_I18N_DIR = Path(__file__).resolve().parent.parent / "i18n"

_ALIASES = {
    "en": "en",
    "eng": "en",
    "english": "en",
    "bn": "bn",
    "bd": "bn",
    "bangla": "bn",
    "bengali": "bn",
    "বাংলা": "bn",
}


def normalize_language(language: str | None) -> str:
    """Map user/locale spellings (``bn-BD``, ``Bangla``...) to ``en``/``bn``.

    Unknown or empty values fall back to English instead of raising, so a
    bad saved preference can never stop the app from starting.
    """
    if not language:
        return DEFAULT_LANGUAGE
    code = str(language).strip().lower().replace("_", "-").split("-")[0]
    return _ALIASES.get(code, _ALIASES.get(str(language).strip().lower(), DEFAULT_LANGUAGE))


def _load(language: str) -> dict[str, str]:
    path = _I18N_DIR / f"{language}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


class Translator:
    """Looks up UI/advisory text by key and language.

    ``translations`` can be injected in tests; by default the JSON files
    shipped in ``baymaxxing/i18n/`` are loaded once.
    """

    def __init__(
        self,
        translations: Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        if translations is None:
            self._translations = {lang: _load(lang) for lang in SUPPORTED_LANGUAGES}
        else:
            self._translations = {
                normalize_language(lang): dict(strings)
                for lang, strings in translations.items()
            }

    def text(self, key: str, language: str = DEFAULT_LANGUAGE, **values: object) -> str:
        """Return ``key`` in ``language``, formatting ``{placeholders}``.

        >>> Translator({"en": {"hi": "Hello {name}"}}).text("hi", "bn", name="Adrita")
        'Hello Adrita'
        """
        lang = normalize_language(language)
        template = (
            self._translations.get(lang, {}).get(key)
            or self._translations.get(DEFAULT_LANGUAGE, {}).get(key)
            or key
        )
        if values:
            try:
                return template.format(**values)
            except (KeyError, IndexError, ValueError):
                return template
        return template

    def has(self, key: str, language: str = DEFAULT_LANGUAGE) -> bool:
        return key in self._translations.get(normalize_language(language), {})
