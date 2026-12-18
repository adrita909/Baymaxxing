"""S4-04: unit tests for advisory, planner, language and UI logic.

Expands the S3-05/S3-07/S3-10 tests with boundary values, exact
warning thresholds, planner edge cases and UI switching behaviour.
"""
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import Forecast, ForecastPoint, ProfileType
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.advisory_service import (
    HealthAdvisoryService,
    category_for_aqi,
    general_advisory,
)
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.planner_service import SafeTimePlanner
from baymaxxing.services.translator import Translator, normalize_language

app = QApplication.instance() or QApplication([])
START = datetime(2026, 12, 19, tzinfo=timezone.utc)


def make_window(**kwargs):
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    return MainWindow(auth_service=AuthService(repo),
                      language="en", language_store={}, **kwargs)


def forecast_of(values):
    return Forecast(0, START, "test", [
        ForecastPoint(START + timedelta(hours=i), v)
        for i, v in enumerate(values)])


# ---- Advisory mapping -------------------------------------------------

@pytest.mark.parametrize("aqi,category", [
    (0, "Good"), (50, "Good"), (51, "Moderate"), (100, "Moderate"),
    (101, "Unhealthy for Sensitive Groups"),
    (150, "Unhealthy for Sensitive Groups"),
    (151, "Unhealthy"), (200, "Unhealthy"),
    (201, "Very Unhealthy"), (300, "Very Unhealthy"),
    (301, "Hazardous"), (500, "Hazardous"),
])
def test_advisory_category_boundaries(aqi, category):
    assert category_for_aqi(aqi, "en") == category
    assert general_advisory(aqi, "en").category == category


def test_advisory_warning_thresholds_exact():
    service = HealthAdvisoryService()
    assert not service.is_warning(150, ProfileType.GENERAL)
    assert service.is_warning(151, ProfileType.GENERAL)
    for profile in (ProfileType.CHILD, ProfileType.ELDERLY,
                    ProfileType.PREGNANT, ProfileType.RESPIRATORY,
                    ProfileType.HEART, ProfileType.OUTDOOR_WORKER):
        assert not service.is_warning(100, profile)
        assert service.is_warning(101, profile)


def test_advisory_profile_note_and_warning_text_both_languages():
    service = HealthAdvisoryService()
    english = service.advise(180, ProfileType.RESPIRATORY, "en")
    bangla = service.advise(180, ProfileType.RESPIRATORY, "bn")
    assert "Warning" in english and "medication" in english
    assert "সতর্কতা" in bangla
    assert english != bangla
    # Below threshold: no warning line.
    assert "Warning" not in service.advise(60, ProfileType.GENERAL, "en")


# ---- Planner ----------------------------------------------------------

def test_planner_windows_never_overlap():
    windows = SafeTimePlanner().safer_windows(
        forecast_of([50] * 24))
    spans = [(w.start, w.end) for w in windows]
    for (start_a, end_a), (start_b, _end_b) in zip(spans, spans[1:]):
        assert end_a <= start_b


def test_planner_skips_gaps_duplicates_and_invalid():
    points = [ForecastPoint(START + timedelta(hours=i), 100)
              for i in range(6)]
    points.append(ForecastPoint(START, 100))            # duplicate
    points.append(ForecastPoint(START + timedelta(hours=30), 9999))
    forecast = Forecast(0, START, "test", points)
    windows = SafeTimePlanner().safer_windows(forecast)
    assert windows
    assert all(w.average_aqi <= 500 for w in windows)


def test_planner_respects_window_and_count_settings():
    planner = SafeTimePlanner(window_hours=3, max_windows=2)
    windows = planner.safer_windows(forecast_of([200 - i for i in range(24)]))
    assert len(windows) == 2
    assert all((w.end - w.start) == timedelta(hours=3) for w in windows)


# ---- Language ---------------------------------------------------------

def test_language_aliases_and_unknown_fallback():
    assert normalize_language("bn-BD") == "bn"
    assert normalize_language("Bangla") == "bn"
    assert normalize_language("en_US") == "en"
    assert normalize_language("fr") == "en"
    assert normalize_language(None) == "en"


def test_translator_missing_key_and_placeholder():
    translator = Translator()
    assert translator.text("no.such.key", "en") == "no.such.key"
    assert "Adrita" in translator.text(
        "common.logged_in_as", "en", name="Adrita")


def test_header_toggle_and_settings_buttons_switch_language():
    store = {}
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    window = MainWindow(auth_service=AuthService(repo),
                        language="en", language_store=store)
    window.lang_button.click()
    assert window.language == "bn"
    assert store.get("language") == "bn"
    window.navigate_to("settings")
    window.settings_screen.english_button.click()
    assert window.language == "en"
    assert store.get("language") == "en"
    # Advisory screen follows the global choice.
    window.set_language("bn")
    assert window.advisory_screen.language_combo.currentData() == "bn"


# ---- UI logic ---------------------------------------------------------

def test_sidebar_labels_follow_language():
    window = make_window()
    english = [window.sidebar.item(i).text()
               for i in range(window.sidebar.count())]
    window.set_language("bn")
    bangla = [window.sidebar.item(i).text()
              for i in range(window.sidebar.count())]
    assert english != bangla


def test_guest_private_screen_redirects_to_login(monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    window = make_window()
    for key in ("diary", "summary", "profile"):
        window.navigate_to(key)
        assert window.current_key() == "login"
    for key in ("dashboard", "forecast", "planner", "advisory", "history"):
        window.navigate_to(key)
        assert window.current_key() == key
