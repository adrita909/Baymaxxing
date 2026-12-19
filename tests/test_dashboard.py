"""S2-04/S2-05: location selection + dashboard (fake AQI service)."""
import os
import sys
from datetime import datetime, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.aqi_category import category_for, colours_for_category
from baymaxxing.domain.models import AQIRecord
from baymaxxing.gui.dashboard_screen import DashboardScreen
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.aqi_status import AQIResult, DataStatus
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.location_service import LocationService

app = QApplication.instance() or QApplication([])


class FakeAQIService:
    def __init__(self, result=None):
        self.calls = []
        self.result = result

    def get_current(self, location):
        self.calls.append(location)
        if self.result is not None:
            return self.result
        record = AQIRecord(
            location_id=location.location_id,
            time=datetime(2026, 12, 18, 10, 30, tzinfo=timezone.utc),
            aqi=142, pm25=55.5, pm10=80.0, co=900.0, no2=30.0, so2=None, o3=40.0,
        )
        return AQIResult(DataStatus.PARTIAL, record, category_for(142),
                         ["so2"], "aqi.partial")


def make_screen(fake=None):
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    locations = LocationService(repo)
    locations.seed_predefined()
    fake = fake or FakeAQIService()
    return DashboardScreen(locations, fake), fake


def test_selector_has_36_locations_in_8_divisions():
    screen, fake = make_screen()
    assert screen.division_combo.count() == 8
    total = 0
    for i in range(screen.division_combo.count()):
        screen.division_combo.setCurrentIndex(i)
        total += screen.location_combo.count()
    assert total == 36
    assert fake.calls  # changing division fetched (S2-04 -> AQIService)


def test_no_fetch_at_construction():
    _screen, fake = make_screen()
    assert fake.calls == []


def test_selection_updates_dashboard():
    screen, fake = make_screen()
    screen.division_combo.setCurrentText("Sylhet")
    screen.location_combo.setCurrentText("Sylhet")
    assert fake.calls[-1].name == "Sylhet"
    assert screen.location_label.text() == "Sylhet, Sylhet"
    assert screen.aqi_label.text() == "142"
    assert screen.category_label.text() == "Unhealthy for Sensitive Groups"
    assert "55.5" in screen.pollutant_labels["pm25"].text()
    assert screen.pollutant_labels["so2"].text() == "—"  # missing, not invented
    assert "2026-12-18 16:30 (Asia/Dhaka)" in screen.timestamp_label.text()
    assert "Open-Meteo" in screen.source_label.text()
    assert screen.notice_label.isVisibleTo(screen) or screen.notice_label.text()


def test_unavailable_state():
    fake = FakeAQIService(AQIResult(DataStatus.UNAVAILABLE,
                                    message_key="aqi.unavailable"))
    screen, _ = make_screen(fake)
    screen.refresh()
    assert screen.aqi_label.text() == "--"
    assert screen.category_label.text() == "AQI unavailable"
    assert "unavailable" in screen.notice_label.text()
    assert all(label.text() == "—" for label in screen.pollutant_labels.values())


def test_stale_state_shows_cached_reading_with_notice():
    record = AQIRecord(location_id=1,
                       time=datetime(2026, 12, 18, 6, 0, tzinfo=timezone.utc),
                       aqi=88, pm25=30.0)
    fake = FakeAQIService(AQIResult(DataStatus.STALE, record, category_for(88),
                                    [], "aqi.stale_cached", True))
    screen, _ = make_screen(fake)
    screen.refresh()
    assert screen.aqi_label.text() == "88"
    assert screen.category_label.text() == "Moderate"
    assert "out of date" in screen.notice_label.text()


def test_service_exception_becomes_unavailable():
    class Boom:
        def get_current(self, location):
            raise RuntimeError("network down")

    screen, _ = make_screen(Boom())
    screen.refresh()  # must not raise
    assert screen.category_label.text() == "AQI unavailable"


@pytest.mark.parametrize("aqi,category", [
    (0, "Good"), (50, "Good"), (51, "Moderate"), (100, "Moderate"),
    (101, "Unhealthy for Sensitive Groups"),
    (150, "Unhealthy for Sensitive Groups"), (151, "Unhealthy"),
    (200, "Unhealthy"), (201, "Very Unhealthy"), (300, "Very Unhealthy"),
    (301, "Hazardous"), (500, "Hazardous"),
])
def test_category_boundaries_and_colours(aqi, category):
    assert category_for(aqi) == category
    background, _text = colours_for_category(category)
    assert background.startswith("#")
    assert colours_for_category(None)[0] == "#e8edf0"


def test_guest_opens_dashboard_and_locations_selection_syncs():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    fake = FakeAQIService()
    window = MainWindow(auth_service=AuthService(repo), aqi_service=fake,
                        language="en", language_store={})
    assert window.current_key() == "dashboard"  # guest, no login needed
    assert fake.calls == []  # construction/navigation did no fetch
    window.navigate_to("locations")
    window.locations_screen.refresh()
    # pick a non-header row in the locations list
    for row in range(window.locations_screen.location_list.count()):
        item = window.locations_screen.location_list.item(row)
        if item.text() == "    Khulna":  # location row, not division header
            window.locations_screen.location_list.setCurrentRow(row)
            break
    assert window.dashboard_screen.selected_location().name == "Khulna"
    assert fake.calls == []  # still no fetch until dashboard shown/refreshed
    window.dashboard_screen.refresh()
    assert fake.calls[-1].name == "Khulna"
