"""S4-02: unit tests for AQI, forecast and history modules.

Category mapping and colours, forecast strategies and selector
fallbacks, provider/API failure handling, and history queries.
"""
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.aqi_category import (
    CATEGORY_LIMITS,
    category_for,
    colours_for_category,
)
from baymaxxing.domain.models import AQIRecord, Forecast, ForecastPoint, Location
from baymaxxing.forecasting.base import ForecastUnavailableError
from baymaxxing.forecasting.external import ExternalForecastStrategy
from baymaxxing.forecasting.statistical import StatisticalForecastStrategy
from baymaxxing.gui.history_screen import HistoryScreen
from baymaxxing.providers.base import AQIProvider, ProviderError
from baymaxxing.services.aqi_service import AQIService
from baymaxxing.services.forecast_service import ForecastService
from baymaxxing.services.translator import Translator

app = QApplication.instance() or QApplication([])
NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)
LOCATION = Location(1, "Dhaka", "Dhaka", 23.81, 90.41)


class StubProvider(AQIProvider):
    def __init__(self, current=None, forecast=None, history=None,
                 fail_times=0):
        self._current, self._forecast = current, forecast
        self._history, self._fail_times = history or [], fail_times
        self.calls = 0

    def fetch_current(self, location):
        self.calls += 1
        if self.calls <= self._fail_times:
            raise ProviderError("offline")
        if self._current is None:
            raise ProviderError("no data")
        return self._current

    def fetch_forecast(self, location):
        if self._forecast is None:
            raise ProviderError("offline")
        return self._forecast

    def fetch_history(self, location, days):
        return self._history


def make_repo():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    return repo


def seed(repo, hours=48, base=100):
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    for i in range(hours):
        repo.save_reading(AQIRecord(
            location.location_id, NOW - timedelta(hours=hours - i),
            aqi=base + i))
    return location


# ---- AQI category mapping ---------------------------------------------

@pytest.mark.parametrize("aqi,category", [
    (0, "Good"), (50, "Good"), (51, "Moderate"), (100, "Moderate"),
    (101, "Unhealthy for Sensitive Groups"),
    (150, "Unhealthy for Sensitive Groups"),
    (151, "Unhealthy"), (200, "Unhealthy"),
    (201, "Very Unhealthy"), (300, "Very Unhealthy"),
    (301, "Hazardous"), (500, "Hazardous"), (999, "Hazardous"),
])
def test_category_mapping_boundaries(aqi, category):
    assert category_for(aqi) == category


def test_every_category_has_distinct_colours():
    colours = [colours_for_category(name) for _limit, name in CATEGORY_LIMITS]
    assert len(set(colours)) == len(colours)
    assert all(bg.startswith("#") and fg.startswith("#")
               for bg, fg in colours)
    # Unknown/None category falls back to neutral colours.
    assert colours_for_category(None) == colours_for_category("unknown")


# ---- AQI service / API failure ----------------------------------------

def test_aqi_service_retries_then_succeeds_and_stores():
    repo = make_repo()
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    provider = StubProvider(
        current=AQIRecord(location.location_id, NOW, aqi=140),
        fail_times=1)
    service = AQIService(provider, repo, retries=2, backoff=0,
                         clock=lambda: NOW)
    result = service.get_current(location)
    assert result.record.aqi == 140
    assert provider.calls == 2
    assert repo.latest_reading(location.location_id).aqi == 140


def test_aqi_service_api_failure_falls_back_to_stored_reading():
    repo = make_repo()
    location = seed(repo, hours=3, base=120)
    service = AQIService(StubProvider(), repo, retries=0, backoff=0,
                         clock=lambda: NOW)
    result = service.get_current(location)
    assert result.record is not None
    assert result.record.aqi == 122  # latest stored reading


def test_aqi_service_api_failure_without_history_is_unavailable():
    repo = make_repo()
    location = repo.add_location("Khulna", "Khulna", 22.82, 89.55)
    service = AQIService(StubProvider(), repo, retries=0, backoff=0,
                         clock=lambda: NOW)
    result = service.get_current(location)
    assert result.record is None or result.record.aqi is None


# ---- Forecast strategies and selector ---------------------------------

def test_statistical_strategy_needs_history_and_labels_method():
    repo = make_repo()
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    strategy = StatisticalForecastStrategy(repo, clock=lambda: NOW)
    assert not strategy.is_available(location)
    with pytest.raises(ForecastUnavailableError):
        strategy.predict(location)
    seed(repo, hours=48)
    assert strategy.is_available(location)
    forecast = strategy.predict(location)
    assert forecast.method == "statistical"
    assert len(forecast.points) == 24
    assert all(0 <= p.aqi <= 500 for p in forecast.points)


def test_selector_provider_failure_falls_back_to_statistical():
    repo = make_repo()
    location = seed(repo, hours=48)
    service = ForecastService([
        ExternalForecastStrategy(StubProvider()),
        StatisticalForecastStrategy(repo, clock=lambda: NOW),
    ])
    assert service.forecast(location).method == "statistical"


def test_selector_prefers_provider_when_available():
    repo = make_repo()
    location = seed(repo, hours=48)
    provider_forecast = Forecast(location.location_id, NOW, "Open-Meteo", [
        ForecastPoint(NOW + timedelta(hours=i), 100) for i in range(24)])
    service = ForecastService([
        ExternalForecastStrategy(StubProvider(forecast=provider_forecast)),
        StatisticalForecastStrategy(repo, clock=lambda: NOW),
    ])
    assert service.forecast(location).method == "Open-Meteo"


# ---- History module ----------------------------------------------------

def test_history_query_returns_only_requested_window():
    repo = make_repo()
    location = seed(repo, hours=72)
    recent = repo.readings_since(
        location.location_id, NOW - timedelta(hours=24))
    assert len(recent) == 24
    assert recent == sorted(recent, key=lambda r: r.time)


def test_history_screen_empty_and_populated_states():
    repo = make_repo()
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    screen = HistoryScreen(Translator(), "en", repo,
                           provider=StubProvider())
    screen.set_location(location)
    screen.refresh()
    assert screen.records == []
    assert screen.table.rowCount() == 0
    seed(repo, hours=24)
    screen.refresh()
    assert len(screen.records) == 24
    assert screen.table.rowCount() == 24
