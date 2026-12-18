import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import QApplication, QMessageBox

from baymaxxing.gui.main_window import MainWindow
from baymaxxing.gui.screens import SCREENS
from baymaxxing.services.session import CurrentUser, Session

app = QApplication.instance() or QApplication([])


def test_window_opens_on_dashboard():
    w = MainWindow()
    assert w.current_key() == "dashboard"


def test_every_screen_is_reachable():
    session = Session()
    session.login(CurrentUser(user_id=1, name="Test"))  # private screens need login
    w = MainWindow(session)
    for spec in SCREENS:
        w.navigate_to(spec.key)
        assert w.current_key() == spec.key
    assert w.stack.count() == len(SCREENS)


def test_guest_can_open_public_screens(monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    w = MainWindow()
    for key in ("dashboard", "locations", "forecast", "advisory", "planner"):
        w.navigate_to(key)
        assert w.current_key() == key


def test_guest_is_redirected_from_private_screens(monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: shown.append(1))
    w = MainWindow()
    for spec in SCREENS:
        if spec.requires_login:
            w.navigate_to(spec.key)
            assert w.current_key() == "login"
    assert shown


def test_continue_as_guest_returns_to_dashboard():
    w = MainWindow()
    w.navigate_to("login")
    w.login_page.guest_btn.click()
    assert w.current_key() == "dashboard"
    assert w.session.is_guest
