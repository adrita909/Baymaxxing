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
import re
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

    def category_text(self, category: str | None,
                      language: str = DEFAULT_LANGUAGE) -> str:
        """Display name for an English AQI category (domain value)."""
        if not category:
            return ""
        key = CATEGORY_KEYS.get(category)
        return self.text(f"category.{key}", language) if key else category

    def method_text(self, method: str | None,
                    language: str = DEFAULT_LANGUAGE) -> str:
        """Display label for a forecast method/source value."""
        if not method:
            return "—"
        key = f"method.{str(method).strip().lower()}"
        return self.text(key, language) if self.has(key, "en") else str(method)

    def error_text(self, message: str,
                   language: str = DEFAULT_LANGUAGE) -> str:
        """Translate a known service-layer error message for display.

        Services raise plain-English ``ValueError`` subclasses (their
        messages are asserted in service tests), so the GUI maps the
        known messages to ``errors.*`` keys here. Unknown messages are
        shown unchanged rather than hidden.
        """
        if normalize_language(language) == "en" or not message:
            return message
        key = _ERROR_KEYS.get(message)
        if key is not None:
            return self.text(key, language)
        for pattern, key, names in _ERROR_PATTERNS:
            match = pattern.match(message)
            if match:
                return self.text(key, language,
                                 **dict(zip(names, match.groups())))
        return message


# English category name (domain.aqi_category) -> i18n key suffix.
CATEGORY_KEYS = {
    "Good": "good",
    "Moderate": "moderate",
    "Unhealthy for Sensitive Groups": "usg",
    "Unhealthy": "unhealthy",
    "Very Unhealthy": "very_unhealthy",
    "Hazardous": "hazardous",
}

# Exact service error message -> i18n key (see Translator.error_text).
_ERROR_KEYS = {
    "Please enter your name.": "errors.enter_name",
    "Please enter a valid email address.": "errors.valid_email",
    "Password must contain at least one letter and one number.":
        "errors.password_letter_number",
    "Passwords do not match.": "login.passwords_mismatch",
    "An account with this email already exists. Please log in.":
        "errors.email_exists",
    "Please enter your email and password.": "errors.enter_email_password",
    "Incorrect email or password.": "errors.incorrect_credentials",
    "Please log in to delete your account.": "errors.login_to_delete",
    "Account not found.": "errors.account_not_found",
    "Incorrect password. Your account has not been deleted.":
        "errors.incorrect_password_delete",
    "Please enter a valid date (YYYY-MM-DD).": "errors.valid_date",
    "The date cannot be in the future.": "errors.future_date",
    "You can only change your own diary records.": "errors.own_records",
    "Duration must be between 1 and 1440 minutes.": "errors.duration_range",
    "Please choose a location from the list.": "errors.choose_location",
    "AQI reference must be between 0 and 500.": "errors.aqi_ref_range",
    "Choose a diary record to edit.": "errors.choose_record_edit",
    "That diary record was not found.": "errors.record_not_found",
    "The start date must be before the end date.":
        "errors.start_before_end",
    "Please log in to use your exposure diary.": "diary.login_prompt",
    "Please log in to use your health profile.": "errors.profile_login",
    "Please choose one of the seven health profiles.":
        "errors.choose_profile",
    "Please log in to save preferred locations.": "locations.login_prompt",
    "That location does not exist.": "errors.location_not_exist",
    "Please log in as an admin to use the admin panel.":
        "errors.admin_login",
    "Only admin accounts can use the admin panel.": "errors.admin_only",
    "Warning threshold must be a whole number between 0 and 500.":
        "errors.threshold_range",
    "Advice text must not be empty in English or Bangla.":
        "errors.advice_empty",
    "AQI must be a whole number between 0 and 500.": "errors.aqi_range",
}

_ERROR_PATTERNS = (
    (re.compile(r"^Name must be (\d+) characters or fewer\.$"),
     "errors.name_too_long", ("max",)),
    (re.compile(r"^Password must be at least (\d+) characters long\.$"),
     "errors.password_min", ("min",)),
    (re.compile(r"^Activity must be one of: (.+)\.$"),
     "errors.activity_choices", ("choices",)),
    (re.compile(r"^Unknown AQI category: (.+)$"),
     "errors.unknown_category", ("category",)),
    (re.compile(r"^Advice text must be (\d+) characters or fewer\.$"),
     "errors.advice_too_long", ("max",)),
)
