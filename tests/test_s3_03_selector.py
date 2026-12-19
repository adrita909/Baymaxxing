"""S3-03 / TC-04: automatic forecast method selector + source label."""
import math
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import AQIRecord, Forecast, ForecastPoint, Location
from baymaxxing.forecasting.base import ForecastStrategy, ForecastUnavailableError
from baymaxxing.forecasting.external import ExternalForecastStrategy
from baymaxxing.forecasting.ml import MLForecastStrategy
from baymaxxing.forecasting.statistical import StatisticalForecastStrategy
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.providers.base import AQIProvider, ProviderError
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.forecast_service import ForecastService

app = QApplication.instance() or QApplication([])
NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)
LOCATION = Location(1, "Dhaka", "Dhaka", 23.81, 90.41)


def make_forecast(method):
    return Forecast(1, NOW, method,
                    [ForecastPoint(NOW + timedelta(hours=i), 100)
                     for i in range(24)])


class StubStrategy(ForecastStrategy):
    def __init__(self, method, available=True, fails=False):
        self.method, self.available, self.fails = method, available, fails

    def is_available(self, location):
        return self.available

    def predict(self, location):
        if self.fails:
            raise ForecastUnavailableError(self.method)
        return make_forecast(self.method)


class StubProvider(AQIProvider):
    def __init__(self, forecast=None, error=False):
        self._forecast, self._error = forecast, error

    def fetch_current(self, location):
        raise ProviderError("unused")

    def fetch_forecast(self, location):
        if self._error:
            raise ProviderError("offline")
        return self._forecast

    def fetch_history(self, location, days):
        return []


def seed_history(repo, hours=240):
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    start = NOW - timedelta(hours=hours)
    for i in range(hours):
        aqi = round(120 + 40 * math.sin(2 * math.pi * (i % 24) / 24) + (i % 7))
        repo.save_reading(AQIRecord(
            location.location_id, start + timedelta(hours=i), aqi=aqi))
    return location


def test_selector_falls_through_unavailable_and_failing():
    service = ForecastService([
        StubStrategy("ml", available=False),
        StubStrategy("Open-Meteo", fails=True),
        StubStrategy("statistical"),
    ])
    forecast = service.forecast(LOCATION)
    assert forecast.method == "statistical"  # source label preserved


def test_selector_none_when_nothing_available():
    service = ForecastService([StubStrategy("ml", available=False),
                               StubStrategy("statistical", fails=True)])
    assert service.forecast(LOCATION) is None


def test_external_strategy_wraps_provider_and_errors():
    ok = ExternalForecastStrategy(StubProvider(make_forecast("Open-Meteo")))
    assert ok.predict(LOCATION).method == "Open-Meteo"
    bad = ExternalForecastStrategy(StubProvider(error=True))
    with pytest.raises(ForecastUnavailableError):
        bad.predict(LOCATION)
    empty = ExternalForecastStrategy(StubProvider(None))
    with pytest.raises(ForecastUnavailableError):
        empty.predict(LOCATION)


@pytest.mark.skipif(
    __import__("importlib").util.find_spec("sklearn") is None,
    reason="scikit-learn not installed")
def test_selector_picks_validated_ml_first():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = seed_history(repo)
    service = ForecastService([
        MLForecastStrategy(repo, clock=lambda: NOW),
        ExternalForecastStrategy(StubProvider(make_forecast("Open-Meteo"))),
        StatisticalForecastStrategy(repo, clock=lambda: NOW),
    ])
    forecast = service.forecast(location)
    assert forecast.method == "ml"
    assert len(forecast.points) == 24


def test_selector_uses_provider_then_statistical_without_ml_history():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = seed_history(repo, hours=30)  # too short for ML
    service = ForecastService([
        MLForecastStrategy(repo, clock=lambda: NOW),
        ExternalForecastStrategy(StubProvider(make_forecast("Open-Meteo"))),
        StatisticalForecastStrategy(repo, clock=lambda: NOW),
    ])
    assert service.forecast(location).method == "Open-Meteo"
    offline = ForecastService([
        MLForecastStrategy(repo, clock=lambda: NOW),
        ExternalForecastStrategy(StubProvider(error=True)),
        StatisticalForecastStrategy(repo, clock=lambda: NOW),
    ])
    assert offline.forecast(location).method == "statistical"


def test_forecast_screen_shows_selected_method_label():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    window = MainWindow(
        auth_service=AuthService(repo), language="en", language_store={},
        forecast_provider=lambda _loc: make_forecast("statistical"))
    window.navigate_to("forecast")
    window.forecast_screen.refresh()
    assert "statistical" in window.forecast_screen.method_label.text()
