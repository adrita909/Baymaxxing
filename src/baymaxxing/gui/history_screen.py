"""S3-11: historical AQI chart (FR-16).

Shows the selected location's stored hourly AQI history as a
colour-coded chart with a summary (count, average, minimum,
maximum) and a table. When no history is stored yet, Refresh asks
the provider for the past week, saves it, and then displays it.
With no available history an explicit empty state is shown and no
values are invented.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..data.repository import DatabaseRepository
from ..domain.aqi_category import category_for, colours_for_category
from ..domain.models import AQIRecord, Location
from ..providers.base import AQIProvider, ProviderError
from ..services.translator import Translator, normalize_language
from .forecast_screen import DEFAULT_LOCATION, ForecastChart, format_time

HISTORY_DAYS = 7
_CATEGORY_KEYS = {
    "Good": "good",
    "Moderate": "moderate",
    "Unhealthy for Sensitive Groups": "usg",
    "Unhealthy": "unhealthy",
    "Very Unhealthy": "very_unhealthy",
    "Hazardous": "hazardous",
}


class HistoryScreen(QWidget):
    def __init__(
        self,
        translator: Translator,
        language: str,
        repository: DatabaseRepository,
        provider: AQIProvider | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self._translator = translator
        self.language = normalize_language(language)
        self._repository = repository
        self._provider = provider
        self.location: Location = DEFAULT_LOCATION
        self._records: list[AQIRecord] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self.title_label = QLabel()
        self.title_label.setObjectName("screenTitle")
        layout.addWidget(self.title_label)
        self.subtitle_label = QLabel()
        self.subtitle_label.setWordWrap(True)
        layout.addWidget(self.subtitle_label)

        row = QHBoxLayout()
        self.refresh_button = QPushButton()
        self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.refresh_button)
        row.addStretch(1)
        layout.addLayout(row)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)
        self.chart = ForecastChart()
        layout.addWidget(self.chart)
        self.table = QTableWidget(0, 3)
        layout.addWidget(self.table, 1)
        self._render()

    @property
    def records(self) -> list[AQIRecord]:
        return list(self._records)

    def set_location(self, location: Location | None) -> None:
        if location is not None:
            changed = location.location_id != self.location.location_id
            self.location = location
            if changed:
                self._records = []
            self._load_stored()
            self._render()

    def set_language(self, language: str, translator=None) -> None:
        if translator is not None:
            self._translator = translator
        self.language = normalize_language(language)
        self._render()

    def _load_stored(self) -> None:
        since = datetime.now(timezone.utc) - timedelta(days=HISTORY_DAYS)
        records = self._repository.readings_since(
            self.location.location_id, since)
        now = datetime.now(timezone.utc)
        self._records = [
            r for r in records
            if r.aqi is not None and 0 <= r.aqi <= 500
            and (r.time.replace(tzinfo=timezone.utc)
                 if r.time.tzinfo is None else r.time) <= now]

    def refresh(self) -> None:
        """Show stored history; fetch and save the past week if empty."""
        self._load_stored()
        latest = max((r.time for r in self._records), default=None)
        if latest is not None and latest.tzinfo is None:
            latest = latest.replace(tzinfo=timezone.utc)
        stale = latest is None or \
            datetime.now(timezone.utc) - latest > timedelta(hours=6)
        if stale and self._provider is not None:
            try:
                fetched = self._provider.fetch_history(
                    self.location, HISTORY_DAYS)
            except Exception:
                fetched = []
            for record in fetched:
                if record.aqi is not None and \
                        record.location_id == self.location.location_id:
                    self._repository.save_reading(record)
            self._load_stored()
        self._render()

    def _render(self) -> None:
        t, lang = self._translator, self.language
        self.title_label.setText(t.text("history.title", lang))
        self.subtitle_label.setText(t.text("history.subtitle", lang))
        self.refresh_button.setText(t.text("common.refresh", lang))
        self.table.setHorizontalHeaderLabels([
            t.text("common.time", lang),
            t.text("common.aqi", lang),
            t.text("common.category", lang),
        ])
        if not self._records:
            self.status_label.setText(t.text("history.empty", lang))
            self.summary_label.setText("")
            self.chart.set_points([])
            self.table.setRowCount(0)
            return
        values = [r.aqi for r in self._records]
        self.status_label.setText(t.text(
            "history.records_shown", lang, count=len(values),
            location=self.location.name))
        self.summary_label.setText(t.text(
            "history.summary", lang,
            average=round(sum(values) / len(values)),
            minimum=min(values), maximum=max(values)))
        from ..domain.models import ForecastPoint
        self.chart.set_points(
            [ForecastPoint(r.time, r.aqi) for r in self._records])
        self.table.setRowCount(len(self._records))
        for row, record in enumerate(reversed(self._records)):
            category = t.category_text(category_for(record.aqi), lang)
            self.table.setItem(row, 0, QTableWidgetItem(format_time(record.time)))
            self.table.setItem(row, 1, QTableWidgetItem(str(record.aqi)))
            self.table.setItem(row, 2, QTableWidgetItem(category))
