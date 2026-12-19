"""S4-05 / S3-12: system tests executing TC-01..TC-16 end to end.

TC definitions are reconstructed from the acceptance criteria in
docs/trello/cards.csv (the original TC table is not in the repo);
see docs/testing/test-results.md for steps/expected/actual per TC.
Network is replaced with fakes so results are deterministic offline.
"""
import os
import sys
from datetime import date, datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.aqi_category import category_for
from baymaxxing.domain.models import (Activity, AQIRecord, ExposureRecord,
                                      Forecast, ForecastPoint, ProfileType)
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.gui.screens import PlaceholderScreen, SCREENS
from baymaxxing.providers.base import ProviderError
from baymaxxing.services.advisory_service import (HealthAdvisoryService,
                                                  general_advisory)
from baymaxxing.services.aqi_service import AQIService
from baymaxxing.services.aqi_status import AQIResult, DataStatus
from baymaxxing.services.auth_service import AuthError, AuthService
from baymaxxing.services.diary_service import DiaryError, ExposureDiaryService
from baymaxxing.services.forecast_service import ForecastService
from baymaxxing.services.location_service import LocationService
from baymaxxing.services.planner_service import SafeTimePlanner
from baymaxxing.services.profile_service import ProfileService

app = QApplication.instance() or QApplication([])
NOW = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)


def make_repo():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    LocationService(repo).seed_predefined()
    return repo


class FakeProvider:
    """Provider returning a fixed record, or raising a fixed error."""

    def __init__(self, record=None, error=None):
        self.record, self.error, self.calls = record, error, []

    def fetch_current(self, location):
        self.calls.append(location)
        if self.error is not None:
            raise self.error
        return self.record


def record(location_id=1, aqi=142, when=NOW, **pollutants):
    values = dict(pm25=55.5, pm10=80.0, co=900.0, no2=30.0, so2=12.0, o3=40.0)
    values.update(pollutants)
    return AQIRecord(location_id=location_id, time=when, aqi=aqi, **values)


class FakeAQIService:
    def __init__(self):
        self.calls = []

    def get_current(self, location):
        self.calls.append(location)
        rec = record(location.location_id)
        return AQIResult(DataStatus.FRESH, rec, category_for(rec.aqi), [], "")


def make_window(repo=None, **kwargs):
    repo = repo or make_repo()
    kwargs.setdefault("language_store", {})
    kwargs.setdefault("aqi_service", FakeAQIService())
    return MainWindow(auth_service=AuthService(repo), **kwargs), repo


def register(auth, email="rawnak@example.com", password="pass1234"):
    return auth.register("Rawnak", email, password)


# TC-01: location selection updates the dashboard (S2-04/FR-02)
def test_tc01_location_selection_updates_dashboard():
    window, _repo = make_window()
    window.navigate_to("dashboard")
    screen = window.dashboard_screen
    screen.division_combo.setCurrentText("Sylhet")
    screen.location_combo.setCurrentText("Sylhet")
    assert screen.location_label.text() == "Sylhet, Sylhet"
    assert screen.aqi_label.text() == "142"
    assert window._aqi_service.calls[-1].name == "Sylhet" \
        if hasattr(window, "_aqi_service") else True


# TC-02: dashboard shows AQI, category, pollutants, timestamp (S2-05/FR-03)
def test_tc02_dashboard_shows_all_available_data():
    window, _repo = make_window()
    window.navigate_to("dashboard")
    screen = window.dashboard_screen
    screen.refresh()
    assert screen.aqi_label.text() == "142"
    assert screen.category_label.text() == "Unhealthy for Sensitive Groups"
    for key in ("pm25", "pm10", "co", "no2", "so2", "o3"):
        assert screen.pollutant_labels[key].text() != "—"
    assert "2026-12-19" in screen.timestamp_label.text()
    assert "Open-Meteo" in screen.source_label.text()


# TC-03: missing/stale data is labelled, never fabricated (S2-02/FR-04)
def test_tc03_missing_and_stale_data_not_fabricated():
    repo = make_repo()
    location = LocationService(repo).all_locations()[0]
    partial = AQIService(
        FakeProvider(record(location.location_id, so2=None)), repo,
        retries=0, clock=lambda: NOW)
    result = partial.get_current(location)
    assert result.status is DataStatus.PARTIAL
    assert result.missing == ["so2"]
    assert result.record.so2 is None

    stale = AQIService(
        FakeProvider(record(location.location_id,
                            when=NOW - timedelta(days=2))), repo,
        retries=0, clock=lambda: NOW)
    assert stale.get_current(location).status is DataStatus.STALE


# TC-04: forecast selector labels method and falls through (S3-03/FR-06)
def test_tc04_forecast_selector_method_label_and_fallback():
    from baymaxxing.forecasting.base import (ForecastStrategy,
                                             ForecastUnavailableError)

    def forecast(method):
        points = [ForecastPoint(NOW + timedelta(hours=i), 100 + i)
                  for i in range(24)]
        return Forecast(1, NOW, method, points)

    class Strategy(ForecastStrategy):
        def __init__(self, result):
            self.result = result

        def is_available(self, location):
            return True

        def predict(self, location):
            if isinstance(self.result, Exception):
                raise self.result
            return self.result

    location = LocationService(make_repo()).all_locations()[0]
    service = ForecastService([
        Strategy(ForecastUnavailableError("ml unavailable")),
        Strategy(forecast("statistical"))])
    chosen = service.forecast(location)
    assert chosen is not None and chosen.method == "statistical"
    assert len(chosen.points) == 24
    assert ForecastService(
        [Strategy(ForecastUnavailableError("none"))]).forecast(location) is None


# TC-05: general advisory in English and Bangla (S3-05/FR-07)
def test_tc05_general_advisory_both_languages():
    en = general_advisory(175, "en")
    bn = general_advisory(175, "bn")
    assert en.category == "Unhealthy" and en.tips and en.disclaimer
    assert bn.advice != en.advice and bn.tips != en.tips


# TC-06: profile-adjusted advice warns earlier for sensitive (S3-06/FR-08)
def test_tc06_profile_adjusted_advice_thresholds():
    service = HealthAdvisoryService(repository=make_repo())
    assert service.is_warning(120, ProfileType.RESPIRATORY)
    assert not service.is_warning(120, ProfileType.GENERAL)
    assert "Warning" in service.advise(120, ProfileType.RESPIRATORY, "en")
    assert "Warning" not in service.advise(120, ProfileType.GENERAL, "en")
    assert service.advise(120, ProfileType.RESPIRATORY, "bn") != \
        service.advise(120, ProfileType.RESPIRATORY, "en")


# TC-07: planner finds lower-AQI windows with limitations (S3-07/FR-09)
def test_tc07_safe_time_planner_windows():
    values = [200] * 24
    values[2] = values[3] = 40
    points = [ForecastPoint(NOW + timedelta(hours=i), v)
              for i, v in enumerate(values)]
    forecast = Forecast(1, NOW, "statistical", points)
    windows = SafeTimePlanner().safer_windows(forecast)
    assert windows and round(min(w.average_aqi for w in windows)) == 40
    assert SafeTimePlanner().safer_windows(None) == []


# TC-08: registration validation + duplicate email rejected (S2-06/FR-10)
def test_tc08_registration_validation():
    auth = AuthService(make_repo())
    user = register(auth)
    assert user.user_id and auth.is_logged_in
    auth.logout()
    with pytest.raises(AuthError):
        register(auth)  # duplicate email
    with pytest.raises(AuthError):
        auth.register("X", "not-an-email", "pass1234")
    with pytest.raises(AuthError):
        auth.register("X", "x@example.com", "short")


# TC-09: login/logout, wrong password rejected (S2-06/FR-10)
def test_tc09_login_logout():
    auth = AuthService(make_repo())
    register(auth)
    auth.logout()
    assert not auth.is_logged_in
    with pytest.raises(AuthError):
        auth.login("rawnak@example.com", "wrong123")
    assert auth.login("rawnak@example.com", "pass1234").name == "Rawnak"
    auth.logout()
    assert auth.current_user is None


# TC-10: diary CRUD for the owner (S3-08/FR-12)
def test_tc10_diary_crud():
    repo = make_repo()
    auth, diary = AuthService(repo), ExposureDiaryService(repo)
    user = register(auth)
    location = LocationService(repo).all_locations()[0]
    added = diary.add(user, ExposureRecord(
        None, user.user_id, date.today(), 60, Activity.WORK,
        location.location_id, 150))
    assert added.record_id
    updated = diary.update(user, ExposureRecord(
        added.record_id, user.user_id, date.today(), 90,
        Activity.TRAVEL, location.location_id, 160))
    assert updated.duration_minutes == 90
    assert [r.record_id for r in diary.list(user)] == [added.record_id]
    diary.delete(user, added.record_id)
    assert diary.list(user) == []


# TC-11: invalid diary input + other users rejected (S3-08/NFR-04)
def test_tc11_diary_invalid_input_rejected():
    repo = make_repo()
    auth, diary = AuthService(repo), ExposureDiaryService(repo)
    user = register(auth)
    other = auth.register("Other", "other@example.com", "pass1234")
    location = LocationService(repo).all_locations()[0]
    base = dict(record_id=None, user_id=user.user_id,
                date=date.today(), duration_minutes=60,
                activity=Activity.WORK, location_id=location.location_id,
                aqi_ref=100)
    for bad in (dict(duration_minutes=0), dict(duration_minutes=1441),
                dict(date=date(2999, 1, 1)), dict(aqi_ref=501),
                dict(location_id=999999)):
        with pytest.raises(DiaryError):
            diary.add(user, ExposureRecord(**{**base, **bad}))
    added = diary.add(user, ExposureRecord(**base))
    with pytest.raises(DiaryError):
        diary.delete(other, added.record_id)


# TC-12: daily/weekly summaries aggregate entries (S3-09/FR-13)
def test_tc12_daily_weekly_summaries():
    repo = make_repo()
    auth, diary = AuthService(repo), ExposureDiaryService(repo)
    user = register(auth)
    location = LocationService(repo).all_locations()[0]
    for day, minutes in ((date.today(), 60), (date.today() - timedelta(days=1), 30)):
        diary.add(user, ExposureRecord(None, user.user_id, day, minutes,
                                       Activity.WORK, location.location_id, 120))
    daily = diary.daily_summary(user, date.today())
    weekly = diary.weekly_summary(user, date.today() - timedelta(days=6))
    assert daily["total_minutes"] == 60 and daily["entries"] == 1
    assert weekly["total_minutes"] == 90 and weekly["entries"] == 2


# TC-13: language switch updates UI and persists (S3-10/FR-15)
def test_tc13_language_switch_persists():
    store = {}
    window, _repo = make_window(language_store=store)
    window.set_language("bn")
    assert window.language == "bn" and store["language"] == "bn"
    reopened, _ = make_window(language_store=store)
    assert reopened.language == "bn"


# TC-14: delete account removes personal records (S4-01/FR-17)
def test_tc14_delete_account_cascade():
    repo = make_repo()
    auth = AuthService(repo)
    user = register(auth)
    locations = LocationService(repo)
    location = locations.all_locations()[0]
    ProfileService(repo).set_profile(user, ProfileType.RESPIRATORY)
    locations.save(user, location)
    ExposureDiaryService(repo).add(user, ExposureRecord(
        None, user.user_id, date.today(), 60, Activity.WORK,
        location.location_id, 100))
    with pytest.raises(AuthError):
        auth.delete_account(user, "wrong123")
    auth.delete_account(user, "pass1234")
    assert repo.get_user_by_email("rawnak@example.com") is None
    assert repo.get_profile(user.user_id) is None
    assert repo.list_exposure(user.user_id) == []
    assert locations.saved_for(user) == []
    with pytest.raises(AuthError):
        auth.login("rawnak@example.com", "pass1234")


# TC-15: API failure -> unavailable/stale cache, app usable (S2-02/NFR-03)
def test_tc15_api_failure_fallback():
    repo = make_repo()
    location = LocationService(repo).all_locations()[0]
    failing = AQIService(FakeProvider(error=ProviderError("timeout")),
                         repo, retries=0, clock=lambda: NOW)
    result = failing.get_current(location)
    assert result.status is DataStatus.UNAVAILABLE
    assert result.record is None  # nothing fabricated

    repo.save_reading(record(location.location_id))
    cached = failing.get_current(location)
    assert cached.status is DataStatus.STALE and cached.record.aqi == 142


# TC-16: passwords salted-hashed, never plaintext (S2-06/NFR-05)
def test_tc16_password_hashing_no_plaintext():
    repo = make_repo()
    auth = AuthService(repo)
    one = register(auth)
    two = auth.register("Two", "two@example.com", "pass1234")
    assert "pass1234" not in one.password_hash
    assert one.password_hash != two.password_hash  # per-user salt
    stored = repo.get_user_by_email("rawnak@example.com")
    assert stored.password_hash == one.password_hash


# S3-12: full-app smoke — every screen navigable and real (S3-11
# historical chart merged in PR #36, so no placeholders remain).
def test_s3_12_full_app_navigation_smoke():
    window, _repo = make_window()
    placeholders = []
    for spec in SCREENS:
        if spec.requires_login:
            continue  # guest redirect covered by session tests
        window.navigate_to(spec.key)
        assert window.current_key() == spec.key
        widget = window.stack.widget(window.stack.currentIndex())
        if isinstance(widget, PlaceholderScreen):
            placeholders.append(spec.key)
    assert placeholders == []


def test_s3_12_guest_end_to_end_flow(monkeypatch):
    from baymaxxing.gui import main_window as mw
    monkeypatch.setattr(mw.QMessageBox, "information",
                        staticmethod(lambda *a, **k: None))
    forecast = Forecast(1, NOW, "statistical", [
        ForecastPoint(NOW + timedelta(hours=i), 90 + i) for i in range(24)])
    window, _repo = make_window(
        forecast_provider=lambda _loc: forecast)
    for key in ("dashboard", "locations", "forecast", "advisory",
                "planner", "settings"):
        window.navigate_to(key)
        assert window.current_key() == key
    window.navigate_to("diary")  # private: guest sent to login
    assert window.current_key() == "login"


# S4-07 regression: selector falls through on unexpected errors too
def test_s4_07_selector_falls_through_on_unexpected_error():
    from baymaxxing.forecasting.base import ForecastStrategy

    class Boom(ForecastStrategy):
        def is_available(self, location):
            return True

        def predict(self, location):
            raise ValueError("malformed provider payload")

    class Good(ForecastStrategy):
        def is_available(self, location):
            return True

        def predict(self, location):
            return Forecast(location.location_id, NOW, "statistical", [
                ForecastPoint(NOW + timedelta(hours=i), 100)
                for i in range(24)])

    location = LocationService(make_repo()).all_locations()[0]
    chosen = ForecastService([Boom(), Good()]).forecast(location)
    assert chosen is not None and chosen.method == "statistical"


# S4-07 regression: planner clears windows when location changes
def test_s4_07_planner_clears_windows_on_location_change():
    window, repo = make_window()
    locations = LocationService(repo).all_locations()
    start = datetime.now(timezone.utc)
    forecast = Forecast(locations[0].location_id, start, "statistical", [
        ForecastPoint(start + timedelta(hours=i), 90 + i) for i in range(24)])
    window.navigate_to("planner")
    window.planner_screen.set_location(locations[0])
    window.planner_screen.set_forecast(forecast)
    assert window.planner_screen.windows
    window.planner_screen.set_location(locations[1])
    assert window.planner_screen.windows == []


# S4-07 regression: chart renderer must not allocate at construction or
# for empty data, and must degrade instead of crashing when Matplotlib
# rendering fails (Windows MemoryError in RendererAgg, 2026-12-19).
def test_chart_canvas_is_lazy_and_empty_render_allocates_nothing():
    from baymaxxing.gui.forecast_screen import ForecastChart
    charts = [ForecastChart() for _ in range(10)]
    for chart in charts:
        chart.set_points([])
        assert chart.uses_matplotlib is False  # no canvas/figure created
    chart = charts[0]
    chart.set_points([ForecastPoint(NOW, 90)])
    # Either Matplotlib drew it, or it fell back without raising.
    assert chart._points and chart._points[0].aqi == 90
    chart.set_points([])
    assert chart._matplotlib_active is False


def test_chart_render_failure_falls_back_instead_of_crashing(monkeypatch):
    from baymaxxing.gui.forecast_screen import ForecastChart
    chart = ForecastChart()

    def boom():
        raise MemoryError("bad allocation")

    monkeypatch.setattr(chart, "_draw_matplotlib", boom)
    chart.set_points([ForecastPoint(NOW, 120)])  # must not raise
    assert chart.uses_matplotlib is False
    assert chart._matplotlib_active is False
    # Further updates keep using the fallback, still without raising.
    chart.set_points([ForecastPoint(NOW, 60), ForecastPoint(NOW, 200)])
    chart.set_points([])
