"""S4-06: usability fixes - screen headings follow the language."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.auth_service import AuthService

app = QApplication.instance() or QApplication([])


def test_all_screen_headings_follow_language_switch():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    window = MainWindow(auth_service=AuthService(repo),
                        language="en", language_store={},
                        forecast_provider=lambda _loc: None)
    screens = {
        "dashboard": window.dashboard_screen,
        "diary": window.diary_screen,
        "summary": window.summary_screen,
        "profile": window.profile_screen,
    }
    english = {key: s.heading_label.text() for key, s in screens.items()}
    window.set_language("bn")
    for key, screen in screens.items():
        assert screen.heading_label.text() != english[key], key
    window.set_language("en")
    for key, screen in screens.items():
        assert screen.heading_label.text() == english[key], key
