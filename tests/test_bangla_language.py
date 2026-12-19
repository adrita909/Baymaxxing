"""Bangla language fix: every screen translates, toggles back, persists.

Regression tests for the report that in Bangla mode most screens (and
the AQI category text) stayed English: Locations/Login had no
set_language at all, several screens translated only their heading,
and the advisory language combo desynced from the app language.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QComboBox, QLabel, QLineEdit, QListWidget, QPushButton,
    QTableWidget,
)

from baymaxxing.data.repository import DatabaseRepository  # noqa: E402
from baymaxxing.domain.aqi_category import category_for  # noqa: E402
from baymaxxing.domain.models import AQIRecord, Forecast, ForecastPoint  # noqa: E402
from baymaxxing.gui.main_window import MainWindow  # noqa: E402
from baymaxxing.services.aqi_status import AQIResult, DataStatus  # noqa: E402
from baymaxxing.services.auth_service import AuthService  # noqa: E402
from baymaxxing.services.translator import Translator  # noqa: E402

app = QApplication.instance() or QApplication([])

I18N = Path(__file__).parent.parent / "src" / "baymaxxing" / "i18n"


class FakeAQIService:
    def __init__(self):
        self.calls = []

    def get_current(self, location):
        self.calls.append(location)
        record = AQIRecord(
            location_id=location.location_id,
            time=datetime(2026, 12, 19, 10, 30, tzinfo=timezone.utc),
            aqi=175, pm25=90.0, pm10=120.0, co=800.0, no2=40.0,
            so2=10.0, o3=30.0)
        return AQIResult(DataStatus.FRESH, record, category_for(175))


def fake_forecast(location):
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    points = [ForecastPoint(now, 175), ForecastPoint(now, 80)]
    return Forecast(location.location_id, now, "statistical", points)


def make_window(store=None, **kwargs):
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    kwargs.setdefault("language", "en")
    kwargs.setdefault("language_store", {} if store is None else store)
    kwargs.setdefault("forecast_provider", fake_forecast)
    kwargs.setdefault("aqi_service", FakeAQIService())
    return MainWindow(auth_service=AuthService(repo), **kwargs), repo


def register(window, email="bn@example.com"):
    window._do_register("Test User", email, "pass1234")
    return window.auth_service.current_user


# ---- translation files -----------------------------------------------------

def test_json_key_parity_and_no_empty_bangla():
    en = json.loads((I18N / "en.json").read_text(encoding="utf-8"))
    bn = json.loads((I18N / "bn.json").read_text(encoding="utf-8"))
    assert set(en) == set(bn)
    assert len(en) > 200
    for key, value in bn.items():
        assert value.strip(), key
    # Placeholders must match so formatting never drops values.
    for key in en:
        assert set(re.findall(r"\{(\w+)\}", en[key])) >= \
            set(re.findall(r"\{(\w+)\}", bn[key])), key


def test_category_and_error_translation_helpers():
    translator = Translator()
    assert translator.category_text("Unhealthy", "bn") == "অস্বাস্থ্যকর"
    assert translator.category_text("Unhealthy", "en") == "Unhealthy"
    assert translator.error_text("Incorrect email or password.", "bn") != \
        "Incorrect email or password."
    assert translator.error_text("Incorrect email or password.", "en") == \
        "Incorrect email or password."
    assert translator.error_text("Some unknown error", "bn") == \
        "Some unknown error"


# ---- toggle covers every screen, and back ----------------------------------

SCREENS = ("dashboard_screen", "locations_screen", "login_page",
           "forecast_screen", "advisory_screen", "planner_screen",
           "history_screen", "diary_screen", "summary_screen",
           "profile_screen", "settings_screen", "admin_screen")


def test_toggle_translates_all_screens_and_back():
    window, _repo = make_window()
    register(window)
    window.dashboard_screen.refresh()
    english = {name: getattr(window, name).heading_label.text()
               for name in SCREENS if hasattr(getattr(window, name),
                                              "heading_label")}
    window.set_language("bn")
    for name, text in english.items():
        heading = getattr(window, name).heading_label.text()
        assert heading != text, name
        assert re.search(r"[ঀ-৿]", heading), (name, heading)
    # Locations + login (previously never translated at all).
    assert window.locations_screen.save_button.text() == \
        "নির্বাচিত স্থান সংরক্ষণ করুন"
    assert "সংরক্ষিত স্থান" in window.locations_screen.saved_label.text()
    assert window.login_page.guest_btn.text() == "অতিথি হিসেবে চালিয়ে যান"
    assert window.login_page.password.placeholderText() == "পাসওয়ার্ড"
    assert window.login_page.register_tab.text() == "নিবন্ধন"
    # Dashboard body + AQI category.
    dash = window.dashboard_screen
    assert dash.division_label.text() == "বিভাগ"
    assert dash.location_field_label.text() == "স্থান"
    assert dash.refresh_button.text() == "রিফ্রেশ"
    assert dash.category_label.text() == "অস্বাস্থ্যকর"
    assert dash.timestamp_label.text().startswith("সর্বশেষ হালনাগাদ:")
    assert dash.source_label.text().startswith("উৎস:")
    # Advisory / diary / profile / settings / admin bodies.
    assert window.advisory_screen.advise_button.text() == "পরামর্শ নিন"
    assert window.advisory_screen.profile_combo.itemText(0) == "সাধারণ"
    assert window.diary_screen.save_button.text() == "রেকর্ড যোগ করুন"
    assert window.diary_screen.activity_combo.itemText(1) == "ভ্রমণ"
    assert window.profile_screen.save_button.text() == \
        "প্রোফাইল সংরক্ষণ করুন"
    assert window.profile_screen.profile_combo.itemText(1) == "শিশু"
    assert window.settings_screen.delete_button.text() == \
        "অ্যাকাউন্ট ও ব্যক্তিগত রেকর্ড মুছুন"
    assert window.admin_screen.save_rule_button.text() == \
        "পরামর্শের নিয়ম সংরক্ষণ করুন"
    assert window.admin_screen.category_combo.itemText(3) == "অস্বাস্থ্যকর"
    # Admin combo data stays the English category key for the service.
    assert window.admin_screen.category_combo.itemData(3) == "Unhealthy"
    # Header / sidebar.
    assert window.login_button.text() == "লগআউট"
    assert "ড্যাশবোর্ড" in window.sidebar.item(0).text()

    window.set_language("en")
    for name, text in english.items():
        assert getattr(window, name).heading_label.text() == text, name
    assert dash.category_label.text() == "Unhealthy"
    assert dash.division_label.text() == "Division"
    assert window.locations_screen.save_button.text() == \
        "Save selected location"
    assert window.login_page.guest_btn.text() == "Continue as Guest"


def test_dashboard_toggle_rerenders_without_refetch():
    window, _repo = make_window()
    window.dashboard_screen.refresh()
    calls = len(window.aqi_service.calls)
    window.set_language("bn")
    assert window.dashboard_screen.category_label.text() == "অস্বাস্থ্যকর"
    window.set_language("en")
    assert window.dashboard_screen.category_label.text() == "Unhealthy"
    assert len(window.aqi_service.calls) == calls  # no refetch on toggle


def test_forecast_planner_history_category_cells_bangla():
    window, _repo = make_window()
    window.forecast_screen.refresh()
    window.planner_screen.refresh()
    window.set_language("bn")
    table = window.forecast_screen.table
    categories = [table.item(row, 2).text() for row in range(table.rowCount())]
    assert "অস্বাস্থ্যকর" in categories
    assert "Unhealthy" not in categories
    assert "পরিসংখ্যানভিত্তিক" in window.forecast_screen.method_label.text()
    planner_items = [window.planner_screen.results_list.item(row).text()
                     for row in range(window.planner_screen.results_list.count())]
    assert planner_items
    assert all("Unhealthy" not in item and "Moderate" not in item
               for item in planner_items)


def test_advisory_bangla_category_advice_and_combo_sync():
    store = {}
    window, _repo = make_window(store=store)
    window.advisory_screen.aqi_spin.setValue(175)
    window.advisory_screen.refresh()
    assert "Unhealthy" in window.advisory_screen.advice_label.text()
    # Choosing Bangla on the advisory screen switches the whole app.
    combo = window.advisory_screen.language_combo
    combo.setCurrentIndex(combo.findData("bn"))
    assert window.language == "bn"
    assert store["language"] == "bn"
    advice = window.advisory_screen.advice_label.text()
    assert "অস্বাস্থ্যকর" in advice and "সতর্কতা" in advice
    assert "অস্বাস্থ্যকর" in window.advisory_screen.general_label.text()
    assert window.dashboard_screen.heading_label.text() == "ড্যাশবোর্ড"
    # And back through the same combo.
    combo.setCurrentIndex(combo.findData("en"))
    assert window.language == "en"
    assert "Unhealthy" in window.advisory_screen.advice_label.text()


def test_diary_and_summary_messages_bangla():
    window, _repo = make_window()
    register(window)
    window.set_language("bn")
    diary = window.diary_screen
    diary.refresh()
    diary.save_button.click()
    assert diary.message_label.text() == "ডায়েরি রেকর্ড যোগ করা হয়েছে।"
    assert "মিনিট" in diary.record_list.item(0).text()
    window.summary_screen.refresh()
    daily = window.summary_screen.daily_label.text()
    assert "আজ" in daily and "মিনিট" in daily
    assert "Today" not in daily and "minutes" not in daily
    # Toggling back re-renders the stored summary in English.
    window.set_language("en")
    assert "Today" in window.summary_screen.daily_label.text()
    assert diary.message_label.text() == "Diary record added."


def test_profile_saved_message_bangla():
    window, _repo = make_window()
    register(window)
    window.set_language("bn")
    window.profile_screen.refresh()
    window.profile_screen.save_button.click()
    assert window.profile_screen.message_label.text() == \
        "প্রোফাইল সংরক্ষণ করা হয়েছে: সাধারণ।"
    assert window.profile_screen.current_label.text() == "সাধারণ"


# ---- persistence ------------------------------------------------------------

def test_persistence_across_window_recreation():
    store = {}
    window, _repo = make_window(store=store)
    window.set_language("bn")
    assert store["language"] == "bn"
    reopened, _repo2 = make_window(store=store, language=None)
    assert reopened.language == "bn"
    assert reopened.locations_screen.heading_label.text() == "স্থানসমূহ"
    assert reopened.login_page.heading_label.text() == "লগইন / নিবন্ধন"


def test_account_language_saved_and_restored_on_login():
    window, repo = make_window()
    user = register(window)
    window.set_language("bn")
    assert repo.get_user_by_email(user.email).language == "bn"
    # A fresh window in English restores Bangla when the user logs in.
    window2, _repo2 = make_window()
    window2.auth_service = AuthService(repo)
    window2._do_login(user.email, "pass1234")
    assert window2.language == "bn"


def test_login_error_shown_in_bangla():
    window, _repo = make_window()
    register(window)
    window.auth_service.logout()
    window.set_language("bn")
    window._do_login("bn@example.com", "wrong123")
    assert window.login_page.error_label.text() == "ইমেইল বা পাসওয়ার্ড ভুল।"


# ---- no English remnants in Bangla mode -------------------------------------

# Known English UI strings that must not appear in Bangla mode.
ENGLISH_REMNANTS = (
    "Division", "Refresh", "Unhealthy", "Moderate", "Last updated",
    "Source:", "All locations", "Saved locations", "Save selected",
    "Remove selected", "Continue as Guest", "Full name", "Password",
    "Confirm password", "salted-hashed", "AQI value", "Health profile",
    "Get advice", "taken from the dashboard", "Heart condition",
    "Child", "Pregnant", "General", "Date", "Duration", "Activity",
    "AQI reference", "Add record", "Your records", "Edit selected",
    "Delete selected", "Diary record", "Today", "minutes total",
    "By activity", "No AQI reference", "Last 7 days", "Minutes per day",
    "Current profile", "Choose profile", "Save profile",
    "Delete profile", "Profile saved", "Account", "Delete account",
    "browsing as a guest", "Warning thresholds", "Advice rules",
    "Save thresholds", "Save advice rule", "Reset thresholds",
    "Admin accounts only", "Log in to", "No saved locations",
    "No diary records", "Select a location",
)
# Intentionally bilingual / proper names / units.
ALLOWED = ("Language", "English", "Trello", "Open-Meteo", "Copernicus",
           "Baymaxxing", "AQI", "PM2.5", "PM10", "CO", "NO2", "SO2", "O3",
           "µg/m³", "UTC", "S2-", "S3-", "S4-", "FR-", "OPT-")


def _visible_texts(window):
    texts = []
    for name in SCREENS:
        screen = getattr(window, name)
        for label in screen.findChildren(QLabel):
            texts.append(label.text())
        for button in screen.findChildren(QPushButton):
            texts.append(button.text())
        for combo in screen.findChildren(QComboBox):
            texts.extend(combo.itemText(i) for i in range(combo.count()))
        for edit in screen.findChildren(QLineEdit):
            texts.append(edit.placeholderText())
        for lst in screen.findChildren(QListWidget):
            texts.extend(lst.item(i).text() for i in range(lst.count()))
        for table in screen.findChildren(QTableWidget):
            for row in range(table.rowCount()):
                for col in range(table.columnCount()):
                    item = table.item(row, col)
                    if item is not None:
                        texts.append(item.text())
            texts.extend(
                table.horizontalHeaderItem(col).text()
                for col in range(table.columnCount())
                if table.horizontalHeaderItem(col) is not None)
    texts.extend(window.sidebar.item(i).text()
                 for i in range(window.sidebar.count()))
    texts.extend([window.user_label.text(), window.login_button.text(),
                  window.windowTitle()])
    return [t for t in texts if t and t.strip()]


def test_no_english_remnants_in_bangla_mode():
    window, _repo = make_window()
    register(window)
    window.dashboard_screen.refresh()
    window.forecast_screen.refresh()
    window.planner_screen.refresh()
    window.diary_screen.refresh()
    window.diary_screen.save_button.click()  # "Diary record added." state
    window.summary_screen.refresh()
    window.profile_screen.refresh()
    window.profile_screen.save_button.click()
    window.locations_screen.refresh()
    window.set_language("bn")
    offenders = []
    for text in _visible_texts(window):
        for remnant in ENGLISH_REMNANTS:
            if remnant in text:
                offenders.append((remnant, text[:80]))
    assert offenders == []
