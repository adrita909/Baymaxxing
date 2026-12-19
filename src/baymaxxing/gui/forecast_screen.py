"""S3-04 / FR-05 / NFR-10: 24-hour forecast view.

Shows hourly forecast values and timestamps in a Matplotlib chart plus
a timeline table, always labels the forecast method/source, and shows
an explicit unavailable-data state instead of inventing values.

The forecast source is injectable: by default the Open-Meteo provider
(S2-01) is used for Dhaka, but S3-12 module integration can later pass
the automatic selector's result through ``set_forecast()`` or a custom
``forecast_provider`` callable without changing this screen.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable
from zoneinfo import ZoneInfo

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..domain.aqi_category import category_for, colours_for_category
from ..domain.models import Forecast, Location
from ..providers.open_meteo import OpenMeteoProvider
from ..services.translator import Translator, normalize_language

DEFAULT_LOCATION = Location(0, "Dhaka", "Dhaka", 23.8103, 90.4125)

# dev's category_for() returns display names (S2-05); map to i18n keys.
_CATEGORY_KEYS = {
    "Good": "good",
    "Moderate": "moderate",
    "Unhealthy for Sensitive Groups": "usg",
    "Unhealthy": "unhealthy",
    "Very Unhealthy": "very_unhealthy",
    "Hazardous": "hazardous",
}


def _colour_for(aqi: int) -> str:
    return colours_for_category(category_for(aqi))[0]
ForecastProvider = Callable[[Location], "Forecast | None"]
_DHAKA = ZoneInfo("Asia/Dhaka")


def format_time(moment: datetime) -> str:
    """Format a timestamp in Bangladesh time for display."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(_DHAKA).strftime("%d %b %H:%M")


def default_forecast_provider(location: Location) -> Forecast | None:
    return OpenMeteoProvider().fetch_forecast(location)


class ForecastChart(QWidget):
    """Matplotlib bar chart of hourly AQI, with a Qt-painted fallback.

    Matplotlib is imported lazily so the rest of the app still starts on
    a machine where it is not installed yet.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(220)
        self._points: list = []
        self._canvas = None
        self._figure = None
        self._matplotlib_failed = False
        self._matplotlib_active = False
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        # The Matplotlib canvas is created lazily on the first non-empty
        # data set. Eagerly creating (and rendering) one canvas per chart
        # at window construction leaked renderer buffers across the many
        # windows a test session creates and could exhaust memory on
        # Windows (MemoryError in RendererAgg via tight_layout).

    @property
    def uses_matplotlib(self) -> bool:
        return self._canvas is not None

    def _ensure_canvas(self) -> bool:
        if self._canvas is not None:
            return True
        if self._matplotlib_failed:
            return False
        try:
            from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
            from matplotlib.figure import Figure

            self._figure = Figure(figsize=(7, 2.8), dpi=100)
            self._canvas = FigureCanvasQTAgg(self._figure)
            self._layout.addWidget(self._canvas)
            return True
        except Exception:  # matplotlib missing/broken: paint bars ourselves
            self._canvas = None
            self._figure = None
            self._matplotlib_failed = True
            return False

    def _disable_matplotlib(self) -> None:
        """Drop the canvas/figure and fall back to Qt painting."""
        if self._canvas is not None:
            self._layout.removeWidget(self._canvas)
            self._canvas.setParent(None)
            self._canvas.deleteLater()
        if self._figure is not None:
            self._figure.clear()
        self._canvas = None
        self._figure = None
        self._matplotlib_failed = True
        self._matplotlib_active = False

    def set_points(self, points: list) -> None:
        self._points = list(points)
        if not self._points:
            # Nothing to draw: never allocate/render a renderer for an
            # empty chart (this was the construction-time crash path).
            self._matplotlib_active = False
            if self._canvas is not None:
                self._canvas.hide()
            self.update()
            return
        if self._ensure_canvas():
            self._canvas.show()
            try:
                self._draw_matplotlib()
                self._matplotlib_active = True
                return
            except Exception:
                # Renderer allocation can fail under memory pressure;
                # degrade to the Qt-painted bars instead of crashing.
                self._disable_matplotlib()
        self.update()

    def closeEvent(self, event) -> None:
        self._disable_matplotlib()
        super().closeEvent(event)

    def _draw_matplotlib(self) -> None:
        figure = self._figure
        figure.clear()
        axis = figure.add_subplot(111)
        if self._points:
            labels = [format_time(p.time)[-5:] for p in self._points]
            values = [p.aqi for p in self._points]
            colours = [_colour_for(p.aqi) for p in self._points]
            axis.bar(range(len(values)), values, color=colours)
            axis.set_xticks(range(len(labels)))
            axis.set_xticklabels(labels, rotation=60, ha="left", fontsize=7)
            axis.set_ylabel("AQI", fontsize=8)
            axis.tick_params(labelsize=7)
            for threshold in (50, 100, 150, 200, 300):
                axis.axhline(threshold, color="#9AA3AB", linewidth=0.6, linestyle="--")
        figure.tight_layout()
        self._canvas.draw_idle()

    def paintEvent(self, event) -> None:  # fallback only (no Matplotlib)
        if self._matplotlib_active or not self._points:
            return super().paintEvent(event)
        painter = QPainter(self)
        width, height = self.width(), self.height()
        maximum = max(max(p.aqi for p in self._points), 100)
        bar_width = max(width / len(self._points) - 2, 2)
        for index, point in enumerate(self._points):
            bar_height = (height - 30) * point.aqi / maximum
            painter.fillRect(
                int(index * (bar_width + 2)),
                int(height - 20 - bar_height),
                int(bar_width),
                int(bar_height),
                QColor(_colour_for(point.aqi)),
            )
        painter.end()


class ForecastScreen(QWidget):
    forecast_loaded = Signal(object)  # Forecast | None, shared with planner

    def __init__(
        self,
        translator: Translator | None = None,
        language: str = "en",
        forecast_provider: ForecastProvider | None = None,
        location: Location = DEFAULT_LOCATION,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._translator = translator or Translator()
        self._language = normalize_language(language)
        self._provider = forecast_provider or default_forecast_provider
        self.location = location
        self._forecast: Forecast | None = None
        self._loaded_once = False

        self.title_label = QLabel()
        self.title_label.setObjectName("screenTitle")
        self.subtitle_label = QLabel()
        self.subtitle_label.setWordWrap(True)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.method_label = QLabel()
        self.method_label.setWordWrap(True)
        self.limitations_label = QLabel()
        self.limitations_label.setWordWrap(True)

        self.refresh_button = QPushButton()
        self.refresh_button.clicked.connect(self.refresh)

        header = QHBoxLayout()
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.refresh_button)

        self.chart = ForecastChart()
        self.table = QTableWidget(0, 3)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(10)
        layout.addLayout(header)
        layout.addWidget(self.subtitle_label)
        layout.addWidget(self.status_label)
        layout.addWidget(self.method_label)
        layout.addWidget(self.chart)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.limitations_label)

        self.set_language(self._language)

    def set_location(self, location: Location | None) -> None:
        """Use the dashboard-selected location for the next refresh."""
        if location is not None and location.location_id != self.location.location_id:
            self.location = location
            self._forecast = None
            self._loaded_once = False
            self._render()
        elif self._forecast is not None and self._forecast.points:
            # Never present a wholly past forecast as next 24 hours.
            last = max(p.time for p in self._forecast.points)
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            if last < datetime.now(timezone.utc):
                self._forecast = None
                self._loaded_once = False
                self._render()

    @property
    def forecast(self) -> Forecast | None:
        return self._forecast

    def set_language(self, language: str, translator=None) -> None:
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        t = self._translator
        lang = self._language
        self.title_label.setText(t.text("forecast.title", lang))
        self.subtitle_label.setText(t.text("forecast.subtitle", lang))
        self.refresh_button.setText(t.text("common.refresh", lang))
        self.limitations_label.setText(t.text("forecast.limitations", lang))
        self.table.setHorizontalHeaderLabels(
            [t.text("common.time", lang), t.text("common.aqi", lang),
             t.text("common.category", lang)]
        )
        self._render()

    def refresh(self) -> None:
        """Load a forecast from the provider; failures show unavailable."""
        self.status_label.setText(self._translator.text("forecast.loading", self._language))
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
        self._render()
        self.forecast_loaded.emit(forecast)

    def _render(self) -> None:
        t, lang = self._translator, self._language
        points = []
        if self._forecast is not None:
            points = sorted(
                (p for p in self._forecast.points if p.aqi is not None and 0 <= p.aqi <= 500),
                key=lambda p: p.time,
            )[:24]
        self.chart.set_points(points)
        self.table.setRowCount(len(points))
        for row, point in enumerate(points):
            category = t.category_text(category_for(point.aqi), lang)
            for column, value in enumerate(
                (format_time(point.time), str(point.aqi), category)
            ):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)
        if points and self._forecast is not None:
            self.status_label.setText(
                f"{t.text('common.location', lang)}: {self.location.name} · "
                + t.text("forecast.hours_shown", lang, count=len(points))
                + " · "
                + t.text("forecast.created_at", lang,
                         time=format_time(self._forecast.created_at))
            )
            self.method_label.setText(
                f"{t.text('common.method', lang)}: "
                f"{t.method_text(self._forecast.method, lang)}"
            )
        elif self._loaded_once:
            self.status_label.setText(t.text("forecast.unavailable", lang))
            self.method_label.setText(f"{t.text('common.method', lang)}: —")
        else:
            self.status_label.setText(t.text("forecast.press_refresh", lang))
            self.method_label.setText(f"{t.text('common.method', lang)}: —")
