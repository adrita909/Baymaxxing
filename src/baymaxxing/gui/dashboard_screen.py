"""S2-04 + S2-05: location selection and the AQI dashboard.

Division/location selectors cover the 36 predefined locations
(S2-04, FR-02); changing the selection asks AQIService for that
location and the dashboard shows the colour-coded AQI, category,
pollutants, timestamp and source (S2-05, FR-03). Missing values
are shown as unavailable, never invented (S2-02).

No network at construction: the first fetch happens when the
screen is first shown, when the selection changes, or on Refresh.
Tests inject a fake AQIService.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..domain.aqi_category import colours_for_category
from ..domain.models import Location
from ..providers.open_meteo import ATTRIBUTION
from ..services.aqi_service import AQIService
from ..services.aqi_status import AQIResult, DataStatus
from ..services.location_service import LocationService
from ..services.translator import Translator, normalize_language

POLLUTANT_LABELS = (
    ("pm25", "PM2.5"),
    ("pm10", "PM10"),
    ("co", "CO"),
    ("no2", "NO2"),
    ("so2", "SO2"),
    ("o3", "O3"),
)
UNIT = "µg/m³"  # Open-Meteo air-quality concentrations

STATUS_NOTICES = {
    DataStatus.FRESH: "",
    DataStatus.PARTIAL: "Some pollutant values are unavailable for this location.",
    DataStatus.STALE: "Showing the last available reading - it may be out of date.",
    DataStatus.UNAVAILABLE: "AQI data is unavailable right now. Please try Refresh.",
}
_NOTICE_KEYS = {
    DataStatus.PARTIAL: "dashboard.notice_partial",
    DataStatus.STALE: "dashboard.notice_stale",
    DataStatus.UNAVAILABLE: "dashboard.notice_unavailable",
}


class DashboardScreen(QWidget):
    def __init__(
        self,
        location_service: LocationService,
        aqi_service: AQIService,
        parent=None,
    ):
        super().__init__(parent)
        self._locations = location_service
        self._aqi = aqi_service
        self._by_division = location_service.by_division()
        self._loaded_location_id: int | None = None
        self._shown_once = False
        self._current_aqi: int | None = None
        self._translator = Translator()
        self._language = "en"
        self._last_location: Location | None = None
        self._last_result: AQIResult | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self.heading_label = QLabel("Dashboard")
        heading = self.heading_label
        heading.setObjectName("screenTitle")
        layout.addWidget(heading)

        # ---- S2-04: division + location selector -------------------
        selector = QHBoxLayout()
        self.division_label = QLabel("Division")
        selector.addWidget(self.division_label)
        self.division_combo = QComboBox()
        self.division_combo.addItems(list(self._by_division))
        if "Dhaka" in self._by_division:
            self.division_combo.setCurrentText("Dhaka")
        selector.addWidget(self.division_combo)
        self.location_field_label = QLabel("Location")
        selector.addWidget(self.location_field_label)
        self.location_combo = QComboBox()
        selector.addWidget(self.location_combo, 1)
        self.refresh_button = QPushButton("Refresh")
        selector.addWidget(self.refresh_button)
        layout.addLayout(selector)

        # ---- S2-05: colour-coded AQI + category --------------------
        self.aqi_card = QFrame()
        self.aqi_card.setObjectName("aqiCard")
        card_layout = QVBoxLayout(self.aqi_card)
        self.location_label = QLabel("")
        self.location_label.setObjectName("aqiLocation")
        self.aqi_label = QLabel("--")
        self.aqi_label.setObjectName("aqiValue")
        self.category_label = QLabel("Select a location or press Refresh")
        self.category_label.setObjectName("aqiCategory")
        for widget in (self.location_label, self.aqi_label, self.category_label):
            card_layout.addWidget(widget)
        layout.addWidget(self.aqi_card)
        self._paint_card(None)

        self.notice_label = QLabel("")
        self.notice_label.setObjectName("messageLabel")
        self.notice_label.setWordWrap(True)
        self.notice_label.hide()
        layout.addWidget(self.notice_label)

        # ---- pollutant panel ---------------------------------------
        panel = QFrame()
        panel.setObjectName("card")
        grid = QGridLayout(panel)
        self.pollutant_labels: dict[str, QLabel] = {}
        for index, (field, label) in enumerate(POLLUTANT_LABELS):
            row, column = divmod(index, 3)
            cell = QVBoxLayout()
            name = QLabel(f"<b>{label}</b>")
            value = QLabel("—")
            cell.addWidget(name)
            cell.addWidget(value)
            grid.addLayout(cell, row, column)
            self.pollutant_labels[field] = value
        layout.addWidget(panel)

        self.timestamp_label = QLabel("")
        layout.addWidget(self.timestamp_label)
        self.source_label = QLabel(f"Source: {ATTRIBUTION}")
        self.source_label.setWordWrap(True)
        layout.addWidget(self.source_label)
        layout.addStretch(1)

        self._fill_locations(self.division_combo.currentText())
        self.division_combo.currentTextChanged.connect(self._on_division_changed)
        self.location_combo.currentIndexChanged.connect(self._on_location_changed)
        self.refresh_button.clicked.connect(self.refresh)

    # ---- selection (S2-04) -----------------------------------------
    def _fill_locations(self, division: str) -> None:
        self.location_combo.blockSignals(True)
        self.location_combo.clear()
        for location in self._by_division.get(division, []):
            self.location_combo.addItem(location.name, location)
        self.location_combo.blockSignals(False)

    @property
    def current_aqi(self) -> int | None:
        """AQI from the last loaded reading, or None (never fetches).

        S3-06: lets the advisory screen start from the dashboard value.
        """
        selected = self.selected_location()
        if selected is None or self._last_location is None \
                or selected.location_id != self._last_location.location_id:
            return None
        return self._current_aqi

    def selected_location(self) -> Location | None:
        return self.location_combo.currentData()

    def set_selected_location(self, location_id: int, fetch: bool = True) -> bool:
        """Select a location by id (e.g. from the Locations screen)."""
        for division, locations in self._by_division.items():
            for index, location in enumerate(locations):
                if location.location_id == location_id:
                    self.division_combo.blockSignals(True)
                    self.division_combo.setCurrentText(division)
                    self.division_combo.blockSignals(False)
                    self._fill_locations(division)
                    self.location_combo.blockSignals(True)
                    self.location_combo.setCurrentIndex(index)
                    self.location_combo.blockSignals(False)
                    if fetch:
                        self.refresh()
                    return True
        return False

    def _on_division_changed(self, division: str) -> None:
        self._fill_locations(division)
        self.refresh()

    def _on_location_changed(self, _index: int) -> None:
        if self.selected_location() is not None:
            self.refresh()

    # ---- data (S2-05) ------------------------------------------------
    def showEvent(self, event) -> None:  # first real show: lazy fetch
        super().showEvent(event)
        if not self._shown_once:
            self._shown_once = True
            QTimer.singleShot(0, self.refresh)

    def refresh_if_stale(self) -> None:
        """Refetch if selection changed or reading is >3h old."""
        location = self.selected_location()
        if not self._shown_once or location is None:
            return
        record = self._last_result.record if self._last_result else None
        aged = False
        if record is not None:
            moment = record.time
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            aged = datetime.now(timezone.utc) - moment > timedelta(hours=3)
        if location.location_id != self._loaded_location_id or aged:
            self.refresh()


    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def set_language(self, language: str, translator=None) -> None:
        """S3-10: translate every label; re-render the last reading
        from stored state so toggling never refetches."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        self.heading_label.setText(self._t("nav.dashboard"))
        self.division_label.setText(self._t("dashboard.division"))
        self.location_field_label.setText(self._t("common.location"))
        self.refresh_button.setText(self._t("common.refresh"))
        self.source_label.setText(
            self._t("dashboard.source", source=ATTRIBUTION))
        if self._last_location is not None and self._last_result is not None:
            self._show_result(self._last_location, self._last_result)
        else:
            self.category_label.setText(self._t("dashboard.select_prompt"))

    def refresh(self) -> None:
        location = self.selected_location()
        if location is None:
            return
        try:
            result = self._aqi.get_current(location)
        except Exception:  # service should not raise, but never crash UI
            result = AQIResult(DataStatus.UNAVAILABLE, message_key="aqi.unavailable")
        self._loaded_location_id = location.location_id
        self._show_result(location, result)

    def _paint_card(self, category: str | None) -> None:
        background, text = colours_for_category(category)
        self.aqi_card.setStyleSheet(
            f"#aqiCard {{ background: {background}; border-radius: 8px; }}"
            f"#aqiCard QLabel {{ color: {text}; }}"
        )

    def _show_result(self, location: Location, result: AQIResult) -> None:
        self._last_location, self._last_result = location, result
        record = result.record
        self._current_aqi = record.aqi if record is not None else None
        self.location_label.setText(f"{location.name}, {location.division}")
        if record is None or record.aqi is None:
            self.aqi_label.setText("--")
            self.category_label.setText(self._t("dashboard.aqi_unavailable"))
            self._paint_card(None)
        else:
            self.aqi_label.setText(str(record.aqi))
            self.category_label.setText(
                self._translator.category_text(result.category,
                                               self._language))
            self._paint_card(result.category)
        for field, _label in POLLUTANT_LABELS:
            value = getattr(record, field) if record is not None else None
            self.pollutant_labels[field].setText(
                "—" if value is None else f"{value:g} {UNIT}"
            )
        if record is not None:
            moment = record.time
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            stamp = moment.astimezone(
                ZoneInfo("Asia/Dhaka")).strftime("%Y-%m-%d %H:%M")
            self.timestamp_label.setText(
                self._t("dashboard.last_updated", time=stamp))
        else:
            self.timestamp_label.setText("")
        notice_key = _NOTICE_KEYS.get(result.status)
        notice = self._t(notice_key) if notice_key else "" 
        self.notice_label.setText(notice)
        self.notice_label.setProperty("error", result.status is DataStatus.UNAVAILABLE)
        self.notice_label.style().unpolish(self.notice_label)
        self.notice_label.style().polish(self.notice_label)
        self.notice_label.setVisible(bool(notice))
