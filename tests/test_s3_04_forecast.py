"""S3-04: forecast view tests on dev (values, timestamps, method)."""
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import Forecast, ForecastPoint
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.auth_service import AuthService

app = QApplication.instance() or QApplication([])
START = datetime(2026, 12, 19, 0, 0, tzinfo=timezone.utc)


def make_forecast(values, method="Test method"):
    points = [ForecastPoint(START + timedelta(hours=i), v)
              for i, v in enumerate(values)]
    return Forecast(location_id=0, created_at=START, method=method, points=points)


def make_window(**kwargs):
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    return MainWindow(auth_service=AuthService(repo), **kwargs)


def test_forecast_screen_shows_values_timestamps_and_method():
    forecast = make_forecast([60 + i for i in range(24)], method="Open-Meteo")
    window = make_window(language="en", language_store={},
                         forecast_provider=lambda loc: Forecast(loc.location_id, forecast.created_at, forecast.method, forecast.points))
    window.navigate_to("forecast")
    window.forecast_screen.refresh()
    assert window.forecast_screen.table.rowCount() == 24
    assert window.forecast_screen.table.item(0, 1).text() == "60"
    assert window.forecast_screen.table.item(0, 0).text()  # timestamp shown
    assert "Open-Meteo" in window.forecast_screen.method_label.text()
    window.set_language("bn")
    assert window.forecast_screen.title_label.text() != "24-hour AQI Forecast"


def test_forecast_unavailable_state():
    def failing_provider(_location):
        raise RuntimeError("offline")

    window = make_window(language="en", language_store={},
                         forecast_provider=failing_provider)
    window.navigate_to("forecast")
    window.forecast_screen.refresh()
    assert window.forecast_screen.table.rowCount() == 0
    assert "unavailable" in window.forecast_screen.status_label.text().lower()
