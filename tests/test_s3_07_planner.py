"""S3-07: safe-time planner (lower-AQI windows, limitations)."""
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
from baymaxxing.services.planner_service import SafeTimePlanner

app = QApplication.instance() or QApplication([])
START = datetime(2026, 12, 19, 0, 0, tzinfo=timezone.utc)


def make_forecast(values):
    points = [ForecastPoint(START + timedelta(hours=i), v)
              for i, v in enumerate(values)]
    return Forecast(location_id=0, created_at=START,
                    method="Test method", points=points)


def test_planner_picks_lowest_windows_chronologically():
    values = [200] * 24
    values[2] = values[3] = 40
    values[10] = values[11] = 60
    values[18] = values[19] = 80
    windows = SafeTimePlanner().safer_windows(make_forecast(values))
    assert len(windows) == 3
    assert [round(w.average_aqi) for w in windows] == [40, 60, 80]
    assert windows == sorted(windows, key=lambda w: w.start)


def test_planner_empty_and_single_point():
    planner = SafeTimePlanner()
    assert planner.safer_windows(None) == []
    assert planner.safer_windows(make_forecast([])) == []
    single = planner.safer_windows(make_forecast([90]))
    assert len(single) == 1 and round(single[0].average_aqi) == 90


def test_planner_screen_shares_forecast_and_limitations():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    forecast = make_forecast([50 + i for i in range(24)])
    window = MainWindow(auth_service=AuthService(repo), language="en",
                        language_store={},
                        forecast_provider=lambda loc: Forecast(loc.location_id, forecast.created_at, forecast.method, forecast.points))
    window.navigate_to("forecast")
    window.forecast_screen.refresh()
    window.navigate_to("planner")
    assert window.current_key() == "planner"
    assert window.planner_screen.windows
    limitations = window.planner_screen.limitations_label.text().lower()
    assert "change" in limitations or "guarantee" in limitations
    window.set_language("bn")
    assert window.planner_screen.title_label.text() != "Safe-Time Planner"
