"""S3-07 / FR-09: safe-time planner screen.

Shows comparatively lower-AQI periods from the 24-hour forecast with a
limitations note (TC-07). It can load its own forecast or reuse one
shared from the forecast screen via ``set_forecast()``.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..domain.aqi_category import category_for
from ..domain.models import Forecast, Location
from ..services.planner_service import SafeTimePlanner, SaferWindow
from ..services.translator import Translator, normalize_language
from .forecast_screen import DEFAULT_LOCATION, ForecastProvider, default_forecast_provider, format_time

_CATEGORY_KEYS = {
    "Good": "good",
    "Moderate": "moderate",
    "Unhealthy for Sensitive Groups": "usg",
    "Unhealthy": "unhealthy",
    "Very Unhealthy": "very_unhealthy",
    "Hazardous": "hazardous",
}


class PlannerScreen(QWidget):
    forecast_loaded = Signal(object)

    def __init__(
        self,
        translator: Translator | None = None,
        language: str = "en",
        forecast_provider: ForecastProvider | None = None,
        planner: SafeTimePlanner | None = None,
        location: Location = DEFAULT_LOCATION,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._translator = translator or Translator()
        self._language = normalize_language(language)
        self._provider = forecast_provider or default_forecast_provider
        self._planner = planner or SafeTimePlanner()
        self.location = location
        self._forecast: Forecast | None = None
        self._loaded_once = False
        self._windows: list[SaferWindow] = []

        self.title_label = QLabel()
        self.title_label.setObjectName("screenTitle")
        self.subtitle_label = QLabel()
        self.subtitle_label.setWordWrap(True)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.results_list = QListWidget()
        self.limitations_label = QLabel()
        self.limitations_label.setWordWrap(True)
        self.refresh_button = QPushButton()
        self.refresh_button.clicked.connect(self.refresh)

        header = QHBoxLayout()
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.refresh_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(10)
        layout.addLayout(header)
        layout.addWidget(self.subtitle_label)
        layout.addWidget(self.status_label)
        layout.addWidget(self.results_list, 1)
        layout.addWidget(self.limitations_label)

        self.set_language(self._language)

    @property
    def windows(self) -> list[SaferWindow]:
        return list(self._windows)

    def set_location(self, location) -> None:
        if location is None:
            return
        # S4-07 regression fix: windows from the previous location must
        # not be shown under the new location's name.
        if getattr(self.location, "location_id", None) != location.location_id:
            self._forecast = None
            self._windows = []
            self._loaded_once = False
        self.location = location
        if self._forecast is not None and self._forecast.points:
            from datetime import datetime, timezone
            last = max(p.time for p in self._forecast.points)
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            if last < datetime.now(timezone.utc):
                self._forecast = None
                self._windows = []
                self._loaded_once = False
        self._render()

    def set_language(self, language: str, translator=None) -> None:
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        t, lang = self._translator, self._language
        self.title_label.setText(t.text("planner.title", lang))
        self.subtitle_label.setText(t.text("planner.subtitle", lang))
        self.refresh_button.setText(t.text("common.refresh", lang))
        self.limitations_label.setText(t.text("planner.limitations", lang))
        self._render()

    def refresh(self) -> None:
        try:
            forecast = self._provider(self.location)
        except Exception:
            forecast = None
        self.set_forecast(forecast)

    def set_forecast(self, forecast: Forecast | None) -> None:
        if forecast is not None and \
                forecast.location_id != self.location.location_id:
            return  # other location's forecast: ignore, don't emit
        if forecast is self._forecast and self._loaded_once:
            self._render()
            return
        self._forecast = forecast
        self._loaded_once = True
        self._windows = self._planner.safer_windows(forecast)
        self._render()
        self.forecast_loaded.emit(forecast)

    def _render(self) -> None:
        t, lang = self._translator, self._language
        self.results_list.clear()
        if self._windows:
            self.status_label.setText(
                f"{t.text('planner.best_times', lang)} — {self.location.name}"
                + (
                    f" · {t.text('common.method', lang)}: "
                    f"{t.method_text(self._forecast.method, lang)}"
                    if self._forecast is not None
                    else ""
                )
                + (
                    " · " + t.text(
                        "forecast.created_at", lang,
                        time=format_time(self._forecast.created_at))
                    if self._forecast is not None else ""
                )
            )
            for window in self._windows:
                category = t.category_text(
                    category_for(round(window.average_aqi)), lang)
                self.results_list.addItem(
                    t.text(
                        "planner.window",
                        lang,
                        start=format_time(window.start),
                        end=format_time(window.end),
                        average=round(window.average_aqi),
                        category=category,
                    )
                )
        elif self._loaded_once:
            self.status_label.setText(
                t.text("planner.unavailable", lang)
                if self._forecast is None
                else t.text("planner.no_periods", lang)
            )
        else:
            self.status_label.setText(t.text("planner.press_refresh", lang))
