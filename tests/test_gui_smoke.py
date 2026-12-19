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
from baymaxxing.services.session import CurrentUser, Role, Session

app = QApplication.instance() or QApplication([])


def test_window_opens_on_dashboard():
    w = MainWindow()
    assert w.current_key() == "dashboard"


def test_every_screen_is_reachable():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    auth = AuthService(repo)
    user = auth.register("Test", "test@example.com", "pass1234", "pass1234")
    repo._execute("UPDATE users SET role='admin' WHERE user_id=?", (user.user_id,))
    auth.login("test@example.com", "pass1234")
    w = MainWindow(auth_service=auth, language_store={})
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
    # In-memory language store: the advisory language combo now syncs
    # app-wide and persists, so tests must not share real QSettings.
    return MainWindow(auth_service=AuthService(repo),
                      language="en", language_store={})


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


# ---- Sprint 3 flows: S3-06 advisory, S3-08 diary, S3-09 summary ----------

def test_advisory_guest_general_then_saved_profile_applies():
    w = make_window()
    w.navigate_to("advisory")  # public screen: guests welcome
    screen = w.advisory_screen
    assert screen.profile_combo.currentData() is ProfileType.GENERAL
    screen.aqi_spin.setValue(120)
    screen.advise_button.click()
    assert "Warning:" not in screen.advice_label.text()  # general warns at 151

    register_via_page(w)
    user = w.auth_service.current_user
    w.profile_service.set_profile(user, ProfileType.RESPIRATORY)
    w.navigate_to("advisory")
    assert screen.profile_combo.currentData() is ProfileType.RESPIRATORY
    screen.aqi_spin.setValue(120)
    screen.advise_button.click()
    assert "Warning:" in screen.advice_label.text()  # sensitive warns at 101
    # Bangla toggle on the advisory screen
    screen.language_combo.setCurrentIndex(screen.language_combo.findData("bn"))
    screen.advise_button.click()
    assert "সতর্কতা" in screen.advice_label.text()


def test_advisory_starts_from_dashboard_aqi():
    w = make_window()
    w.dashboard_screen._current_aqi = 175  # as if a reading had loaded
    w.dashboard_screen._last_location = w.dashboard_screen.selected_location()
    w.navigate_to("advisory")
    assert w.advisory_screen.aqi_spin.value() == 175
    assert "dashboard" in w.advisory_screen.source_label.text()


def test_diary_crud_and_summary_flow():
    w = make_window()
    register_via_page(w)
    w.navigate_to("diary")
    screen = w.diary_screen
    assert screen.location_combo.count() == 36
    assert "No diary records yet" in screen.record_list.item(0).text()

    screen.duration_spin.setValue(45)
    screen.aqi_spin.setValue(160)
    screen.save_button.click()
    assert "added" in screen.message_label.text()
    assert screen.record_list.count() == 1
    assert "45 min" in screen.record_list.item(0).text()

    screen.record_list.setCurrentRow(0)
    screen.edit_button.click()
    assert screen.save_button.text() == "Save changes"
    screen.duration_spin.setValue(90)
    screen.save_button.click()
    assert "updated" in screen.message_label.text()
    assert "90 min" in screen.record_list.item(0).text()

    w.navigate_to("summary")
    assert "90 minutes" in w.summary_screen.daily_label.text()
    assert "90 minutes" in w.summary_screen.weekly_label.text()
    assert w.summary_screen.chart._per_day[-1]["total_minutes"] == 90

    w.navigate_to("diary")
    screen.record_list.setCurrentRow(0)
    screen.delete_button.click()
    assert "deleted" in screen.message_label.text()
    assert "No diary records yet" in screen.record_list.item(0).text()
    w.navigate_to("summary")
    assert "No exposure records" in w.summary_screen.daily_label.text()


def test_settings_guest_sees_no_delete_controls():
    w = make_window()
    w.navigate_to("settings")
    assert w.current_key() == "settings"
    assert w.settings_screen.delete_button.isHidden()
    assert not w.settings_screen.login_button.isHidden()
    assert "guest" in w.settings_screen.account_label.text()


def test_delete_account_flow_wrong_then_correct_password():
    w = make_window()
    register_via_page(w)
    w.navigate_to("profile")
    w.profile_screen.profile_combo.setCurrentIndex(1)
    w.profile_screen.save_button.click()
    w.navigate_to("settings")
    assert not w.settings_screen.delete_button.isHidden()
    assert "r@example.com" in w.settings_screen.account_label.text()

    # Wrong password: error shown, account and session intact.
    assert w.settings_screen.delete_account("wrong123") is False
    assert "not been deleted" in w.settings_screen.message_label.text()
    assert w.session.is_registered
    assert w.auth_service.current_user is not None

    # Correct password: deleted, back to guest on the dashboard.
    assert w.settings_screen.delete_account("passw0rd") is True
    assert w.current_key() == "dashboard"
    assert w.session.is_guest
    assert w.auth_service.current_user is None
    w.navigate_to("settings")
    assert w.settings_screen.delete_button.isHidden()
