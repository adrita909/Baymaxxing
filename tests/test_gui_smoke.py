import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtWidgets import QApplication, QMessageBox

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import ProfileType
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.gui.screens import SCREENS
from baymaxxing.services.auth_service import AuthService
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


# ---- S2-06 / S2-07 / S2-09 flows (in-memory database) ---------------------

def make_window():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    return MainWindow(auth_service=AuthService(repo))


def register_via_page(w, name="Rawnak", email="r@example.com", password="passw0rd"):
    w.navigate_to("login")
    page = w.login_page
    page.register_tab.click()
    page.name.setText(name)
    page.email.setText(email)
    page.password.setText(password)
    page.confirm.setText(password)
    page.submit_btn.click()


def test_register_via_login_page_syncs_session_and_returns_to_pending(monkeypatch):
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    w = make_window()
    w.navigate_to("profile")  # guest: redirected, profile remembered
    assert w.current_key() == "login"
    register_via_page(w)
    assert w.session.is_registered
    assert w.auth_service.current_user.email == "r@example.com"
    assert w.current_key() == "profile"
    assert w.login_button.text() == "Logout"
    assert w.user_label.text() == "Rawnak"
    w.login_button.click()  # logout from a private screen
    assert w.session.is_guest
    assert w.auth_service.current_user is None
    assert w.current_key() == "dashboard"


def test_register_confirm_password_mismatch_shows_error():
    w = make_window()
    w.navigate_to("login")
    page = w.login_page
    page.register_tab.click()
    page.name.setText("Rawnak")
    page.email.setText("r@example.com")
    page.password.setText("passw0rd")
    page.confirm.setText("different1")
    page.submit_btn.click()
    assert w.session.is_guest
    assert w.current_key() == "login"
    assert "do not match" in page.error_label.text()


def test_wrong_password_shows_error_then_correct_login_works():
    w = make_window()
    w.auth_service.register("Rawnak", "r@example.com", "passw0rd", "passw0rd")
    w.auth_service.logout()
    w.navigate_to("login")
    page = w.login_page
    page.email.setText("r@example.com")
    page.password.setText("wrong123")
    page.submit_btn.click()
    assert w.session.is_guest
    assert "Incorrect email or password" in page.error_label.text()
    page.password.setText("passw0rd")
    page.submit_btn.click()
    assert w.session.is_registered
    assert w.current_key() == "dashboard"


def test_profile_save_flow():
    w = make_window()
    register_via_page(w)
    w.navigate_to("profile")
    screen = w.profile_screen
    index = screen.profile_combo.findData(ProfileType.RESPIRATORY)
    screen.profile_combo.setCurrentIndex(index)
    screen.save_button.click()
    user = w.auth_service.current_user
    assert w.profile_service.get_profile(user).profile_type is ProfileType.RESPIRATORY
    assert "saved" in screen.message_label.text().lower()


def test_guest_save_location_prompts_login_then_saved_flow():
    w = make_window()
    w.navigate_to("locations")
    screen = w.locations_screen
    assert screen.location_list.count() > 36  # division headers + 36 locations
    screen.location_list.setCurrentRow(1)  # first location under a header
    screen.save_button.click()
    assert w.current_key() == "login"
    register_via_page(w)
    assert w.current_key() == "locations"  # back to where the guest was
    screen.location_list.setCurrentRow(1)
    screen.save_button.click()
    user = w.auth_service.current_user
    assert len(w.location_service.saved_for(user)) == 1
    screen.saved_list.setCurrentRow(0)
    screen.remove_button.click()
    assert w.location_service.saved_for(user) == []
