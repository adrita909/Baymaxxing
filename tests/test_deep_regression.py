"""S4-07/S4-05 deep-test regression tests (2026-12-19 audit)."""
import os
import sys
from datetime import date, datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.aqi_category import category_for
from baymaxxing.domain.models import (Activity, AQIRecord, ExposureRecord,
                                      Forecast, ForecastPoint, Location,
                                      ProfileType)
from baymaxxing.forecasting.external import ExternalForecastStrategy
from baymaxxing.forecasting.statistical import StatisticalForecastStrategy
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.providers.base import ProviderError
from baymaxxing.providers.open_meteo import _record
from baymaxxing.services.admin_service import AdminError, AdminService
from baymaxxing.services.aqi_service import AQIService, DataStatus
from baymaxxing.services.auth_service import AuthError, AuthService
from baymaxxing.services.diary_service import DiaryError, ExposureDiaryService
from baymaxxing.services.location_service import LocationService

app = QApplication.instance() or QApplication([])
NOW = datetime.now(timezone.utc)
LOC = Location(1, "Dhaka", "Dhaka", 23.8, 90.4)
LOC2 = Location(2, "Sylhet", "Sylhet", 24.9, 91.9)


def repo():
    r = DatabaseRepository(":memory:")
    r.initialise_schema()
    LocationService(r).seed_predefined()
    return r


def window(**kw):
    r = repo()
    kw.setdefault("language", "en")
    kw.setdefault("language_store", {})
    return MainWindow(auth_service=AuthService(r), **kw), r


def forecast(loc, start=None, aqi=90):
    start = start or NOW
    return Forecast(loc.location_id, start, "test",
                    [ForecastPoint(start + timedelta(hours=i), aqi)
                     for i in range(24)])


# --- screens / caching -------------------------------------------------

def test_app_starts_on_dhaka_and_language_toggle_keeps_location():
    w, _ = window()
    assert w.dashboard_screen.selected_location().name == "Dhaka"
    w.navigate_to("locations")
    w.set_language("bn")
    assert w.dashboard_screen.selected_location().name == "Dhaka"
    w.set_language("en")
    assert w.dashboard_screen.selected_location().name == "Dhaka"


def test_planner_rejects_other_location_forecast():
    w, _ = window()
    w.navigate_to("planner")
    w.planner_screen.set_location(LOC)
    w.planner_screen.set_forecast(forecast(LOC2))
    assert w.planner_screen.windows == []
    w.planner_screen.set_forecast(forecast(LOC))
    assert w.planner_screen.windows
    assert "created" in w.planner_screen.status_label.text().lower()


def test_planner_refresh_syncs_forecast_screen():
    w, _ = window(forecast_provider=lambda loc: forecast(loc))
    w.navigate_to("planner")
    w.planner_screen.refresh()
    assert w.planner_screen.windows
    assert w.forecast_screen.table.rowCount() == 24


def test_past_forecast_cleared_on_revisit():
    past = forecast(LOC, NOW - timedelta(days=2))
    w, _ = window(forecast_provider=lambda loc: forecast(loc))
    w.navigate_to("forecast")
    w.forecast_screen.set_location(LOC)
    w.forecast_screen.set_forecast(past)
    w.forecast_screen.set_location(LOC)
    assert w.forecast_screen.forecast is None


def test_advisory_does_not_use_stale_dashboard_aqi():
    w, _ = window()
    w.dashboard_screen._current_aqi = 80
    w.dashboard_screen._last_location = LOC
    w.dashboard_screen.set_selected_location(LOC2.location_id, fetch=False)
    assert w.dashboard_screen.current_aqi is None


def test_history_malformed_provider_does_not_crash():
    class Bad:
        def fetch_history(self, location, days):
            raise ValueError("malformed")

    w, _ = window()
    w.history_screen._provider = Bad()
    w.history_screen.refresh()  # must not raise


def test_history_revisit_reloads_and_hides_future():
    w, r = window()
    w.navigate_to("history")
    loc = w.history_screen.location
    r.save_reading(AQIRecord(loc.location_id, NOW - timedelta(hours=1), 111))
    r.save_reading(AQIRecord(loc.location_id, NOW + timedelta(days=1), 222))
    w.history_screen.set_location(loc)
    assert [rec.aqi for rec in w.history_screen._records] == [111]


# --- auth / transient state ---------------------------------------------

def _register(w, email):
    w.navigate_to("login")
    page = w.login_page
    page.register_tab.click()
    page.name.setText("User")
    page.email.setText(email)
    page.password.setText("pass1234")
    page.confirm.setText("pass1234")
    page.submit_btn.click()


def test_password_cleared_on_guest_continue_and_register_failure(monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    w, _ = window()
    _register(w, "a@example.com")
    w._on_login_button()  # logout
    page = w.login_page
    page.login_tab.click()
    page.email.setText("a@example.com")
    page.password.setText("pass1234")
    page.guest_btn.click()
    assert page.password.text() == ""
    _register(w, "a@example.com")  # duplicate -> failure
    assert page.password.text() == "" and page.confirm.text() == ""


def test_cross_user_transient_state_reset(monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    w, _ = window()
    _register(w, "a@example.com")
    w.profile_screen.profile_combo.setCurrentIndex(
        w.profile_screen.profile_combo.findData(ProfileType.HEART))
    w.profile_screen.save_button.click()
    w.diary_screen.duration_spin.setValue(77)
    w._on_login_button()
    _register(w, "b@example.com")
    assert "Heart" not in w.profile_screen.message_label.text()
    assert w.diary_screen.duration_spin.value() != 77
    assert w.diary_screen._editing_id is None


def test_pending_redirect_abandoned_by_public_navigation(monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    w, _ = window()
    w.navigate_to("diary")
    assert w.current_key() == "login"
    w.navigate_to("dashboard")
    _register(w, "a@example.com")
    assert w.current_key() == "dashboard"


def test_guest_language_restored_after_logout(monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    w, _ = window()
    _register(w, "a@example.com")  # account language en
    w._on_login_button()
    w.set_language("bn")  # guest choice
    w.navigate_to("login")
    page = w.login_page
    page.login_tab.click()
    page.email.setText("a@example.com")
    page.password.setText("pass1234")
    page.submit_btn.click()
    assert w.language == "en"  # account preference applies
    w._on_login_button()
    assert w.language == "bn"  # guest preference restored


@pytest.mark.parametrize("email", ["a@b..com", "a..b@example.com",
                                   "a@-example.com", "a@b.c"])
def test_malformed_emails_rejected(email):
    auth = AuthService(repo())
    with pytest.raises(AuthError):
        auth.register("A", email, "pass1234", "pass1234")


# --- provider / services -------------------------------------------------

def test_open_meteo_malformed_payloads_raise_provider_error():
    for values in ({"us_aqi": "abc"}, {"us_aqi": True}, "nope"):
        with pytest.raises(ProviderError):
            _record(1, NOW.isoformat(), values)


def test_open_meteo_offset_timestamp_converted():
    record = _record(1, "2026-12-19T12:00:00+06:00", {"us_aqi": 100})
    assert record.time.hour == 6  # UTC


def test_aqi_service_rejects_wrong_location_and_future():
    class Stub:
        def __init__(self, record):
            self.record = record

        def fetch_current(self, location):
            return self.record

    for record in (AQIRecord(99, NOW, 100),
                   AQIRecord(1, NOW + timedelta(days=1), 100),
                   AQIRecord(1, NOW, float("nan"))):
        svc = AQIService(Stub(record), repo(), backoff=0)
        assert svc.get_current(LOC).status == DataStatus.UNAVAILABLE


def test_statistical_forecast_rejects_stale_history():
    r = repo()
    loc = LocationService(r).all_locations()[0]
    r.save_reading(AQIRecord(loc.location_id, NOW - timedelta(days=13), 150))
    strategy = StatisticalForecastStrategy(r)
    assert not strategy.is_available(loc)


def test_external_forecast_caps_and_rejects_wrong_location():
    class Stub:
        def fetch_forecast(self, location):
            return forecast(LOC, aqi=900)

    result = ExternalForecastStrategy(Stub()).predict(LOC)
    assert all(p.aqi <= 500 for p in result.points)

    class Wrong:
        def fetch_forecast(self, location):
            return forecast(LOC2)

    with pytest.raises(Exception):
        ExternalForecastStrategy(Wrong()).predict(LOC)


def test_diary_auto_reference_clamped_and_huge_id():
    r = repo()
    auth = AuthService(r)
    user = auth.register("A", "a@example.com", "pass1234", "pass1234")
    loc = LocationService(r).all_locations()[0]
    r.save_reading(AQIRecord(loc.location_id, NOW, 750))
    diary = ExposureDiaryService(r)
    record = diary.add(user, ExposureRecord(None, user.user_id, date.today(), 30, Activity.WORK, loc.location_id))
    assert record.aqi_ref == 500
    with pytest.raises(DiaryError):
        diary.delete(user, 10 ** 30)


def test_admin_invalid_inputs_raise_admin_error():
    r = repo()
    auth = AuthService(r)
    admin = auth.register("A", "a@example.com", "pass1234", "pass1234")
    r._execute("UPDATE users SET role='admin' WHERE user_id=?",
               (admin.user_id,))
    admin = auth.login("a@example.com", "pass1234")
    svc = AdminService(r)
    with pytest.raises(AdminError):
        svc.set_advice_rule(admin, "Good", ProfileType.GENERAL, 123, "x")
    with pytest.raises(AdminError):
        svc.set_threshold(admin, "nope", 100)


def test_category_for_invalid():
    with pytest.raises(ValueError):
        category_for(-1)
    with pytest.raises(ValueError):
        category_for(float("nan"))


def test_saved_locations_most_recent_first():
    r = repo()
    auth = AuthService(r)
    user = auth.register("A", "a@example.com", "pass1234", "pass1234")
    locations = LocationService(r)
    first, second = locations.all_locations()[:2]
    locations.save(user, first.location_id)
    locations.save(user, second.location_id)
    assert locations.saved_for(user)[0].location_id == second.location_id
