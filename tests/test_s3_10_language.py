"""S3-10 / TC-13: Bangla/English language switch tests (on dev)."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.translator import Translator, normalize_language

app = QApplication.instance() or QApplication([])


def make_window(**kwargs):
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    return MainWindow(auth_service=AuthService(repo), **kwargs)


def test_normalize_language_aliases():
    assert normalize_language("bn-BD") == "bn"
    assert normalize_language("Bangla") == "bn"
    assert normalize_language("en_US") == "en"
    assert normalize_language("fr") == "en"
    assert normalize_language(None) == "en"


def test_translator_fallback_and_formatting():
    translator = Translator({"en": {"hi": "Hello {name}"}, "bn": {}})
    assert translator.text("hi", "bn", name="Adrita") == "Hello Adrita"
    assert translator.text("missing.key", "bn") == "missing.key"


def test_shipped_translations_have_same_keys():
    translator = Translator()
    for key in ("forecast.title", "advice.unhealthy", "planner.limitations",
                "settings.language", "advisory.disclaimer"):
        assert translator.has(key, "en")
        assert translator.has(key, "bn")
        assert translator.text(key, "bn") != translator.text(key, "en")


def test_language_switch_updates_ui_and_persists():
    store = {}
    window = make_window(language="en", language_store=store)
    assert window.settings_screen.heading_label.text() == "Settings"
    # S4-01 delete controls still exist alongside the language switch.
    assert window.settings_screen.delete_button is not None

    window.settings_screen.bangla_button.click()
    assert window.language == "bn"
    assert store["language"] == "bn"  # persisted preference
    assert window.settings_screen.heading_label.text() == "সেটিংস"
    assert window.advisory_screen.heading_label.text() == "স্বাস্থ্য পরামর্শ"
    assert window.advisory_screen.language_combo.currentData() == "bn"
    assert window.lang_button.text() == "EN"

    reopened = make_window(language_store=store)
    assert reopened.language == "bn"

    window.lang_button.click()  # header toggle back to English
    assert window.language == "en"
    assert store["language"] == "en"
