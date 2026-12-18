"""S3-09: Exposure Summary screen (daily/weekly, simple bar chart)."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from ..services.auth_service import AuthService
from ..services.diary_service import ExposureDiaryService
from ..services.translator import Translator, normalize_language


class MinutesBarChart(QWidget):
    """Seven vertical bars, one per day; Qt painting only, no new deps."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._per_day: list[dict] = []
        self._no_data_text = "No data"
        self.setMinimumHeight(160)

    def set_no_data_text(self, text: str) -> None:
        self._no_data_text = text
        self.update()

    def set_data(self, per_day: list[dict]) -> None:
        self._per_day = per_day
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        if not self._per_day:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             self._no_data_text)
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


def _summary_text(title: str, summary: dict,
                  translator: Translator | None = None,
                  language: str = "en") -> str:
    t = translator or Translator()
    lang = normalize_language(language)
    if summary["entries"] == 0:
        return f"<b>{title}</b><br>{t.text('summary.none', lang)}"
    by_activity = ", ".join(
        t.text("summary.activity_minutes", lang,
               activity=t.text(f"activity.{name}", lang), minutes=minutes)
        for name, minutes in summary["by_activity"].items() if minutes
    )
    aqi = (
        t.text("summary.average_aqi", lang,
               average=summary["average_aqi"], maximum=summary["max_aqi"])
        if summary["average_aqi"] is not None
        else t.text("summary.no_aqi", lang)
    )
    records = t.text("summary.records", lang, entries=summary["entries"],
                     minutes=summary["total_minutes"])
    activities = t.text("summary.by_activity", lang, activities=by_activity)
    return f"<b>{title}</b><br>{records}<br>{activities}<br>{aqi}"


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
        self._translator = Translator()
        self._language = "en"
        self._daily: dict | None = None
        self._weekly: dict | None = None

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
        self.chart_title_label = QLabel(
            "<b>Minutes per day (last 7 days)</b>")
        chart_layout.addWidget(self.chart_title_label)
        self.chart = MinutesBarChart()
        chart_layout.addWidget(self.chart)
        layout.addWidget(chart_card)
        layout.addStretch(1)


    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def set_language(self, language: str, translator=None) -> None:
        """S3-10: translate heading/chart and re-render the stored
        summaries in the new language."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        self.heading_label.setText(self._t("nav.summary"))
        self.chart_title_label.setText(self._t("summary.chart_title"))
        self.chart.set_no_data_text(self._t("summary.no_data"))
        self._render()

    def _render(self) -> None:
        if self._daily is None or self._weekly is None:
            if self._auth.current_user is None:
                self.daily_label.setText(self._t("summary.login_prompt"))
                self.weekly_label.setText("")
            return
        daily, weekly = self._daily, self._weekly
        self.daily_label.setText(_summary_text(
            self._t("summary.today", date=daily["date"]), daily,
            self._translator, self._language))
        self.weekly_label.setText(_summary_text(
            self._t("summary.last_7_days", start=weekly["week_start"],
                    end=weekly["week_end"]),
            weekly, self._translator, self._language))

    def refresh(self) -> None:
        user = self._auth.current_user
        if user is None:
            self._daily = self._weekly = None
            self._render()
            self.chart.set_data([])
            return
        today = date.today()
        self._daily = self._diary.daily_summary(user, today)
        self._weekly = self._diary.weekly_summary(
            user, today - timedelta(days=6))
        self._render()
        self.chart.set_data(self._weekly["per_day"])
