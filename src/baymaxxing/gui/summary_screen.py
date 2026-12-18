"""S3-09: Exposure Summary screen (daily/weekly, simple bar chart)."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from ..services.auth_service import AuthService
from ..services.diary_service import ExposureDiaryService


class MinutesBarChart(QWidget):
    """Seven vertical bars, one per day; Qt painting only, no new deps."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._per_day: list[dict] = []
        self.setMinimumHeight(160)

    def set_data(self, per_day: list[dict]) -> None:
        self._per_day = per_day
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        if not self._per_day:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No data")
            return
        max_minutes = max((day["total_minutes"] for day in self._per_day), default=0)
        slot = self.width() / len(self._per_day)
        bar_width = max(12, int(slot * 0.55))
        baseline = self.height() - 28
        painter.setPen(QColor("#124b5f"))
        painter.drawLine(8, baseline, self.width() - 8, baseline)
        for index, day in enumerate(self._per_day):
            minutes = day["total_minutes"]
            height = int((baseline - 24) * minutes / max_minutes) if max_minutes else 0
            x = int(index * slot + (slot - bar_width) / 2)
            painter.setBrush(QColor("#1f6f8b"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(x, baseline - height, bar_width, height)
            painter.setPen(QColor("#124b5f"))
            painter.drawText(
                int(index * slot), baseline + 4, int(slot), 20,
                Qt.AlignmentFlag.AlignCenter, day["date"][5:],  # MM-DD
            )
            if minutes:
                painter.drawText(
                    int(index * slot), baseline - height - 22, int(slot), 20,
                    Qt.AlignmentFlag.AlignCenter, str(minutes),
                )


def _summary_text(title: str, summary: dict) -> str:
    if summary["entries"] == 0:
        return f"<b>{title}</b><br>No exposure records in this period yet."
    by_activity = ", ".join(
        f"{name}: {minutes} min"
        for name, minutes in summary["by_activity"].items() if minutes
    )
    aqi = (
        f"Average AQI reference: {summary['average_aqi']}, "
        f"highest: {summary['max_aqi']}."
        if summary["average_aqi"] is not None
        else "No AQI reference recorded."
    )
    return (
        f"<b>{title}</b><br>"
        f"{summary['entries']} record(s), {summary['total_minutes']} minutes total."
        f"<br>By activity: {by_activity}.<br>{aqi}"
    )


class SummaryScreen(QWidget):
    def __init__(
        self,
        diary_service: ExposureDiaryService,
        auth_service: AuthService,
        parent=None,
    ):
        super().__init__(parent)
        self._diary = diary_service
        self._auth = auth_service

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self.heading_label = QLabel("Exposure Summary")
        heading = self.heading_label
        heading.setObjectName("screenTitle")
        layout.addWidget(heading)

        self.daily_label = QLabel("")
        self.daily_label.setObjectName("card")
        self.daily_label.setWordWrap(True)
        layout.addWidget(self.daily_label)

        self.weekly_label = QLabel("")
        self.weekly_label.setObjectName("card")
        self.weekly_label.setWordWrap(True)
        layout.addWidget(self.weekly_label)

        chart_card = QFrame()
        chart_card.setObjectName("card")
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.addWidget(QLabel("<b>Minutes per day (last 7 days)</b>"))
        self.chart = MinutesBarChart()
        chart_layout.addWidget(self.chart)
        layout.addWidget(chart_card)
        layout.addStretch(1)


    def set_language(self, language: str, translator=None) -> None:
        """S4-06 usability fix: heading follows Bangla/English choice."""
        if translator is not None:
            self.heading_label.setText(translator.text("nav.summary", language))

    def refresh(self) -> None:
        user = self._auth.current_user
        if user is None:
            self.daily_label.setText("Log in to see your exposure summary.")
            self.weekly_label.setText("")
            self.chart.set_data([])
            return
        today = date.today()
        daily = self._diary.daily_summary(user, today)
        weekly = self._diary.weekly_summary(user, today - timedelta(days=6))
        self.daily_label.setText(_summary_text(f"Today ({daily['date']})", daily))
        self.weekly_label.setText(_summary_text(
            f"Last 7 days ({weekly['week_start']} to {weekly['week_end']})", weekly
        ))
        self.chart.set_data(weekly["per_day"])
