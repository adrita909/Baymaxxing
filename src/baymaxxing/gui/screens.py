"""Screen registry + placeholder screens.

Each planned screen (proposal section 4.2) is registered once in SCREENS.
Later sprints replace PlaceholderScreen with the real widget by changing the
`factory` of the matching ScreenSpec - navigation code does not change.
"""
from dataclasses import dataclass, field
from typing import Callable, List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class PlaceholderScreen(QWidget):
    def __init__(self, title: str, components: List[str], card_id: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)

        heading = QLabel(title)
        heading.setObjectName("screenTitle")
        layout.addWidget(heading)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.addWidget(QLabel(f"<b>Planned components</b>  (Trello card {card_id})"))
        for item in components:
            card_layout.addWidget(QLabel(f"•  {item}"))
        layout.addWidget(card)
        layout.addStretch(1)


@dataclass
class ScreenSpec:
    key: str
    title: str
    requires_login: bool = False
    card_id: str = ""
    components: List[str] = field(default_factory=list)
    factory: Callable[["ScreenSpec"], QWidget] = None

    def build(self) -> QWidget:
        if self.factory:
            return self.factory(self)
        return PlaceholderScreen(self.title, self.components, self.card_id)


SCREENS: List[ScreenSpec] = [
    ScreenSpec("dashboard", "Dashboard", False, "S2-05",
               ["Location selector", "AQI value and category", "Pollutant summary",
                "Data timestamp", "Forecast overview"]),
    ScreenSpec("locations", "Locations", False, "S2-04",
               ["Division headings", "36 predefined urban locations", "Saved locations (registered users)"]),
    ScreenSpec("forecast", "Forecast", False, "S3-04",
               ["24-hour chart / timeline", "Selected method / source label", "Unavailable-data notice"]),
    ScreenSpec("advisory", "Health Advisory", False, "S3-05",
               ["AQI category guidance", "Profile-adjusted advice", "Bangla / English toggle"]),
    ScreenSpec("planner", "Safe-time Planner", False, "S3-07",
               ["Lower-AQI forecast periods", "Limitations note"]),
    ScreenSpec("history", "AQI History", False, "S3-11",
               ["Historical AQI chart"]),
    ScreenSpec("diary", "Exposure Diary", True, "S3-08",
               ["Date, duration, activity, location", "View / edit / delete records"]),
    ScreenSpec("summary", "Exposure Summary", True, "S3-09",
               ["Daily and weekly summary", "Simple visualization"]),
    ScreenSpec("profile", "Health Profile", True, "S2-07",
               ["Profile selection (7 profiles)", "Preferences and saved settings"]),
    ScreenSpec("settings", "Settings", False, "S3-10 / S4-01",
               ["Language selection", "Saved locations", "Account deletion"]),
    ScreenSpec("admin", "Admin Panel", True, "OPT-01",
               ["Edit advice rules", "Edit warning thresholds (admin only)"]),
    ScreenSpec("login", "Login / Register", False, "S2-06",
               ["Account creation", "Login", "Validation messages"]),
]
