"""OPT-01: optional admin panel — role check, edits, migration, GUI gate."""
import os
import sqlite3
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import ProfileType
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.admin_service import AdminError, AdminService
from baymaxxing.services.advisory_service import HealthAdvisoryService
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.session import Feature, Session, CurrentUser, Role

app = QApplication.instance() or QApplication([])


def make(tmp_path):
    repo = DatabaseRepository(str(tmp_path / "test.db"))
    repo.initialise_schema()
    auth = AuthService(repo)
    advisory = HealthAdvisoryService(repository=repo)  # seeds rules/thresholds
    admin = AdminService(repo, admin_emails={"boss@example.com"})
    return repo, auth, advisory, admin


def make_admin(auth, repo):
    user = auth.register("Boss", "boss@example.com", "pass1234")
    repo.set_user_role(user.email, "admin")
    return repo.get_user_by_email(user.email)


def test_guest_and_plain_user_are_rejected(tmp_path):
    repo, auth, _adv, admin = make(tmp_path)
    plain = auth.register("Plain", "plain@example.com", "pass1234")
    for actor in (None, plain):
        with pytest.raises(AdminError):
            admin.thresholds(actor)
        with pytest.raises(AdminError):
            admin.set_threshold(actor, ProfileType.CHILD, 80)
        with pytest.raises(AdminError):
            admin.set_advice_rule(actor, "Good", ProfileType.GENERAL, "x", "y")
        with pytest.raises(AdminError):
            admin.reset_defaults(actor)


def test_env_listed_email_is_admin_and_registers_with_role(tmp_path, monkeypatch):
    repo, auth, _adv, admin = make(tmp_path)
    monkeypatch.setenv("BAYMAXXING_ADMIN_EMAILS", "boss@example.com")
    user = auth.register("Boss", "boss@example.com", "pass1234")
    assert user.role == "admin"
    assert repo.get_user_by_email(user.email).role == "admin"
    assert admin.is_admin(user)


def test_threshold_edit_persists_and_changes_advisory_warning(tmp_path):
    repo, auth, advisory, admin = make(tmp_path)
    boss = make_admin(auth, repo)
    assert advisory.is_warning(90, ProfileType.CHILD) is False  # default 101
    admin.set_threshold(boss, ProfileType.CHILD, 80)
    assert repo.get_threshold(ProfileType.CHILD) == 80
    assert advisory.threshold_for(ProfileType.CHILD) == 80
    assert advisory.is_warning(90, ProfileType.CHILD) is True
    assert "(80)" in advisory.advise(90, ProfileType.CHILD)


def test_advice_rule_edit_persists_and_is_used(tmp_path):
    repo, auth, advisory, admin = make(tmp_path)
    boss = make_admin(auth, repo)
    admin.set_advice_rule(boss, "Good", ProfileType.CHILD,
                          "Custom child advice.", "কাস্টম শিশু পরামর্শ।")
    assert repo.get_advice_rule("Good", ProfileType.CHILD) == (
        "Custom child advice.", "কাস্টম শিশু পরামর্শ।")
    assert "Custom child advice." in advisory.advise(30, ProfileType.CHILD)
    assert "কাস্টম শিশু পরামর্শ।" in advisory.advise(
        30, ProfileType.CHILD, language="bn")
    # Other profiles keep the default band text.
    assert "Custom child advice." not in advisory.advise(30, ProfileType.GENERAL)


def test_validation_rejects_bad_edits(tmp_path):
    repo, auth, _adv, admin = make(tmp_path)
    boss = make_admin(auth, repo)
    for bad in (-1, 501, 10.5, True, "80"):
        with pytest.raises(AdminError):
            admin.set_threshold(boss, ProfileType.CHILD, bad)
    with pytest.raises(AdminError):
        admin.set_advice_rule(boss, "Nope", ProfileType.CHILD, "x", "y")
    with pytest.raises(AdminError):
        admin.set_advice_rule(boss, "Good", ProfileType.CHILD, "  ", "y")
    with pytest.raises(AdminError):
        admin.set_advice_rule(boss, "Good", ProfileType.CHILD, "x" * 501, "y")


def test_reset_defaults(tmp_path):
    repo, auth, advisory, admin = make(tmp_path)
    boss = make_admin(auth, repo)
    admin.set_threshold(boss, ProfileType.GENERAL, 42)
    admin.set_advice_rule(boss, "Good", ProfileType.GENERAL, "Changed.", "বদল।")
    admin.reset_defaults(boss)
    assert advisory.threshold_for(ProfileType.GENERAL) == 151
    assert "Changed." not in advisory.advise(30, ProfileType.GENERAL)
    assert len(admin.advice_rules(boss)) == 42  # 6 categories x 7 profiles


def test_migration_adds_role_to_old_database(tmp_path):
    path = str(tmp_path / "old.db")
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, "
        "password_hash TEXT NOT NULL, "
        "language TEXT NOT NULL DEFAULT 'en')")
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Old", "old@example.com", "scrypt$placeholder"))
    conn.commit()
    conn.close()

    repo = DatabaseRepository(path)
    repo.initialise_schema()  # must add role + advice_rules/thresholds
    user = repo.get_user_by_email("old@example.com")
    assert user.role == "user"
    assert repo.set_user_role("old@example.com", "admin") is True
    assert repo.get_user_by_email("old@example.com").role == "admin"
    repo.initialise_schema()  # idempotent


def test_session_admin_feature_gate():
    session = Session()
    assert session.can_access(Feature.ADMIN_PANEL) is False
    session.login(CurrentUser(1, "Plain", Role.USER))
    assert session.can_access(Feature.ADMIN_PANEL) is False
    session.login(CurrentUser(2, "Boss", Role.ADMIN))
    assert session.can_access(Feature.ADMIN_PANEL) is True


def make_window(tmp_path):
    repo = DatabaseRepository(str(tmp_path / "gui.db"))
    repo.initialise_schema()
    return MainWindow(auth_service=AuthService(repo),
                      language="en", language_store={}), repo


def test_gui_admin_sees_panel_and_can_save(tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: None))
    window, repo = make_window(tmp_path)
    boss = window.auth_service.register("Boss", "boss@example.com", "pass1234")
    repo.set_user_role(boss.email, "admin")
    window.auth_service.logout()
    window._do_login("boss@example.com", "pass1234")
    admin_row = window._index_by_key["admin"]
    assert window.sidebar.item(admin_row).isHidden() is False
    window.navigate_to("admin")
    assert window.current_key() == "admin"
    assert window.admin_screen.save_thresholds_button.isEnabled()
    window.admin_screen.threshold_spins[ProfileType.CHILD].setValue(75)
    window.admin_screen.save_thresholds_button.click()
    assert repo.get_threshold(ProfileType.CHILD) == 75
    assert "saved" in window.admin_screen.status_label.text()


def test_gui_non_admin_blocked_and_entry_hidden(tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QMessageBox, "information",
                        staticmethod(lambda *a, **k: None))
    window, _repo = make_window(tmp_path)
    window._do_register("Plain", "plain@example.com", "pass1234")
    admin_row = window._index_by_key["admin"]
    assert window.sidebar.item(admin_row).isHidden() is True
    window.navigate_to("admin")
    assert window.current_key() == "dashboard"  # gated, not the panel
    assert window.admin_screen.save_thresholds_button.isEnabled() is False
    # Guest: login redirect via requires_login.
    window._continue_as_guest()
    window.navigate_to("admin")
    assert window.current_key() == "login"
