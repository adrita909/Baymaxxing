"""S3-11: historical AQI chart, summary and empty state."""
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import AQIRecord
from baymaxxing.gui.history_screen import HistoryScreen
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.providers.base import AQIProvider, ProviderError
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.translator import Translator

app = QApplication.instance() or QApplication([])
NOW = datetime.now(timezone.utc)


class StubProvider(AQIProvider):
    def __init__(self, records=None, error=False):
        self._records, self._error = records or [], error

    def fetch_current(self, location):
        raise ProviderError("unused")

    def fetch_forecast(self, location):
        return None

    def fetch_history(self, location, days):
        if self._error:
            raise ProviderError("offline")
        return [AQIRecord(location.location_id, r.time, aqi=r.aqi)
                for r in self._records]


def make_repo_with_history(hours=48):
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    for i in range(hours):
        repo.save_reading(AQIRecord(
            location.location_id,
            NOW - timedelta(hours=hours - i), aqi=80 + i))
    return repo, location


def test_history_shows_chart_table_and_summary():
    repo, location = make_repo_with_history()
    screen = HistoryScreen(Translator(), "en", repo)
    screen.set_location(location)
    screen.refresh()
    assert len(screen.records) == 48
    assert screen.table.rowCount() == 48
    assert "48" in screen.status_label.text()
    assert "Average" in screen.summary_label.text()


def test_history_empty_state_without_data_or_provider():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = repo.add_location("Khulna", "Khulna", 22.82, 89.55)
    screen = HistoryScreen(Translator(), "en", repo,
                           provider=StubProvider(error=True))
    screen.set_location(location)
    screen.refresh()
    assert screen.records == []
    assert screen.table.rowCount() == 0
    assert "No historical" in screen.status_label.text()


def test_history_refresh_fetches_and_saves_past_week():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    fetched = [AQIRecord(0, NOW - timedelta(hours=24 - i), aqi=90 + i)
               for i in range(24)]
    screen = HistoryScreen(Translator(), "en", repo,
                           provider=StubProvider(fetched))
    screen.set_location(location)
    screen.refresh()
    assert len(screen.records) == 24
    # Saved to the database, so a second load needs no provider.
    again = HistoryScreen(Translator(), "bn", repo)
    again.set_location(location)
    again.refresh()
    assert len(again.records) == 24
    assert again.title_label.text() != "AQI History"


def test_history_screen_wired_in_main_window():
    repo, _location = make_repo_with_history()
    window = MainWindow(auth_service=AuthService(repo), language="en",
                        language_store={},
                        forecast_provider=lambda _loc: None)
    window.navigate_to("history")
    assert window.current_key() == "history"
    window.set_language("bn")
    assert window.history_screen.title_label.text() != "AQI History"
