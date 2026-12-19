"""Main window: header + sidebar navigation + stacked content area.

S3-10: Bangla/English language switch (header toggle + Settings),
persisted with QSettings and applied to sidebar/header/advisory.
"""
from __future__ import annotations

from typing import MutableMapping

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton, QScrollArea,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..data.repository import DatabaseRepository
from ..providers.open_meteo import OpenMeteoProvider
from ..forecasting.external import ExternalForecastStrategy
from ..forecasting.ml import MLForecastStrategy
from ..forecasting.statistical import StatisticalForecastStrategy
from ..services.forecast_service import ForecastService
from ..services.admin_service import AdminService
from ..services.advisory_service import HealthAdvisoryService
from ..services.aqi_service import AQIService
from ..services.auth_service import AuthError, AuthService
from ..services.diary_service import ExposureDiaryService
from ..services.location_service import LocationService
from ..services.profile_service import ProfileService
from ..services.session import CurrentUser, Role, Session
from ..services.translator import Translator, normalize_language
from .admin_screen import AdminScreen
from .advisory_screen import AdvisoryScreen
from .dashboard_screen import DashboardScreen
from .diary_screen import DiaryScreen
from .forecast_screen import ForecastProvider, ForecastScreen
from .history_screen import HistoryScreen
from .planner_screen import PlannerScreen
from .locations_screen import LocationsScreen
from .login_page import LoginPage
from .profile_screen import ProfileScreen
from .settings_screen import SettingsScreen
from .summary_screen import SummaryScreen
from .screens import SCREENS, ScreenSpec
from .styles import STYLESHEET


class MainWindow(QMainWindow):
    def __init__(self, session: Session | None = None,
                 auth_service: AuthService | None = None,
                 db_path: str = "baymaxxing.db",
                 aqi_service: AQIService | None = None,
                 language: str | None = None,
                 language_store: MutableMapping | None = None,
                 translator: Translator | None = None,
                 forecast_provider: ForecastProvider | None = None):
        super().__init__()
        self.setWindowTitle("Baymaxxing - AQI Tracking, Prediction and Health Advisory")
        self.resize(1100, 700)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(STYLESHEET)

        # S2-03: the app always starts as a guest. Session is the UI
        # session; AuthService (S2-06) owns the real account check and
        # the two are kept in sync on login/register/logout.
        self.session = session or Session()
        # S3-10: persisted Bangla/English preference (injectable for tests).
        self.translator = translator or Translator()
        self._language_store = language_store
        self._settings = None if language_store is not None else QSettings(
            "Baymaxxing", "Baymaxxing")
        self.language = normalize_language(language or self._load_language())
        self._repository = None
        if auth_service is None:
            self._repository = DatabaseRepository(db_path)
            self._repository.initialise_schema()
            auth_service = AuthService(self._repository)
        self.auth_service = auth_service
        if language is None and auth_service.current_user is not None:
            # A returning user's saved account language wins over the
            # device preference (users.language was previously ignored).
            self.language = normalize_language(
                auth_service.current_user.language)
        repository = auth_service.repository
        repository.initialise_schema()
        self.profile_service = ProfileService(repository)
        self.location_service = LocationService(repository)
        self.location_service.seed_predefined()  # S2-09: 36 locations
        # S2-04/S2-05: dashboard data; injectable so tests stay offline.
        self.aqi_service = aqi_service or AQIService(
            OpenMeteoProvider(), repository)
        # Sprint 3 (S3-06/08/09): same shared repository.
        self.advisory_service = HealthAdvisoryService(repository=repository)
        self.admin_service = AdminService(repository)  # OPT-01
        self.diary_service = ExposureDiaryService(repository)
        self._pending_key = None  # private screen a guest asked for
        self._guest_language = self.language
        self._session_user_id = None
        self._index_by_key = {}
        self._specs = {}

        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setSpacing(0)
        self.sidebar = QListWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(220)
        self.stack = QStackedWidget()
        body.addWidget(self.sidebar)
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)
        self.setCentralWidget(root)

        self.login_page = LoginPage()
        self.login_page.login_requested.connect(self._do_login)
        self.login_page.register_requested.connect(self._do_register)
        self.login_page.guest_requested.connect(self._continue_as_guest)
        self.profile_screen = ProfileScreen(self.profile_service, self.auth_service)
        self.dashboard_screen = DashboardScreen(
            self.location_service, self.aqi_service)
        self.advisory_screen = AdvisoryScreen(
            self.advisory_service, self.auth_service, self.profile_service,
            aqi_provider=lambda: self.dashboard_screen.current_aqi)
        self.diary_screen = DiaryScreen(
            self.diary_service, self.location_service, self.auth_service)
        self.summary_screen = SummaryScreen(
            self.diary_service, self.auth_service)
        self.settings_screen = SettingsScreen(
            self.auth_service,
            on_account_deleted=self._account_deleted,
            on_login_required=self._prompt_login_for_settings,
            translator=self.translator,
            language=self.language,
        )
        self.settings_screen.language_changed.connect(self.set_language)
        self.advisory_screen.language_changed.connect(self.set_language)
        # S3-03: automatic method selector (ML -> provider ->
        # statistical) unless a provider was injected for tests.
        if forecast_provider is None:
            self.forecast_service = ForecastService([
                MLForecastStrategy(repository),
                ExternalForecastStrategy(OpenMeteoProvider()),
                StatisticalForecastStrategy(repository),
            ])
            forecast_provider = self.forecast_service.forecast
        # S3-04: forecast view; location follows the dashboard selection.
        self.forecast_screen = ForecastScreen(
            self.translator, self.language,
            forecast_provider=forecast_provider)
        # S3-07: safe-time planner sharing the forecast screen's data.
        self.planner_screen = PlannerScreen(
            self.translator, self.language,
            forecast_provider=forecast_provider)
        self.forecast_screen.forecast_loaded.connect(
            self.planner_screen.set_forecast)
        self.planner_screen.forecast_loaded.connect(
            self.forecast_screen.set_forecast)
        # S3-11: historical AQI chart for the selected location.
        self.history_screen = HistoryScreen(
            self.translator, self.language, repository,
            provider=OpenMeteoProvider())
        self.admin_screen = AdminScreen(
            self.admin_service, self.auth_service)  # OPT-01
        self.locations_screen = LocationsScreen(
            self.location_service, self.auth_service,
            on_login_required=self._prompt_login_for_locations,
            on_location_selected=self._select_dashboard_location,
        )

        self._populate()
        self.sidebar.currentRowChanged.connect(self._on_row_changed)
        self.session.subscribe(lambda _s: self._refresh_session_ui())
        if self.auth_service.current_user is not None and self.session.is_guest:
            self.session.login(self._session_user(self.auth_service.current_user))
        elif self.session.is_registered and (
                self.auth_service.current_user is None
                or self.auth_service.current_user.user_id
                != self.session.user.user_id):
            # Injected mismatched session/auth must not grant access.
            self.session.logout()
        self.set_language(self.language, persist=False)
        self._refresh_session_ui()
        self.navigate_to("dashboard")

    @property
    def logged_in(self) -> bool:
        """Kept so older code that reads window.logged_in still works."""
        return self.session.is_registered

    @property
    def current_user(self):
        return self.auth_service.current_user

    # ---- language (S3-10 / FR-15) ---------------------------------------
    def _load_language(self) -> str:
        if self._language_store is not None:
            return str(self._language_store.get("language", "en"))
        return str(self._settings.value("language", "en"))

    def _save_language(self, device: bool = True) -> None:
        if device:
            if self._language_store is not None:
                self._language_store["language"] = self.language
            else:
                self._settings.setValue("language", self.language)
                self._settings.sync()
            if self.auth_service.current_user is None:
                self._guest_language = self.language
        user = self.auth_service.current_user
        if user is not None:
            user.language = self.language
            self.auth_service.repository.set_language(
                user.user_id, self.language)

    def set_language(self, language: str, persist: bool = True,
                     device: bool = True) -> None:
        """Apply Bangla/English to supported UI text and save the choice."""
        self.language = normalize_language(language)
        if persist:
            self._save_language(device=device)
        t, lang = self.translator, self.language
        self.setWindowTitle(t.text("main.window_title", lang))
        self.lang_button.setText("বাংলা" if lang == "en" else "EN")
        self.lang_button.setToolTip(t.text("settings.language", lang))
        for row, spec in enumerate(SCREENS):
            label = t.text(f"nav.{spec.key}", lang)
            if label == f"nav.{spec.key}":
                label = spec.title
            if spec.requires_login:
                label += "  " + t.text("nav.login_required_suffix", lang)
            item = self.sidebar.item(row)
            if item is not None:
                item.setText(label)
        for screen in (self.dashboard_screen, self.locations_screen,
                       self.login_page, self.forecast_screen,
                       self.advisory_screen, self.planner_screen,
                       self.history_screen, self.diary_screen,
                       self.summary_screen, self.profile_screen,
                       self.settings_screen, self.admin_screen):
            screen.set_language(lang, self.translator)
        # Screens re-render their own dynamic content above; a full
        # session refresh here would clobber in-progress edits
        # (advisory AQI/profile, diary form, admin rule text).
        self._refresh_session_ui(refresh_screens=False)

    def _toggle_language(self) -> None:
        self.set_language("bn" if self.language == "en" else "en")

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("header")
        row = QHBoxLayout(header)
        row.setContentsMargins(20, 10, 20, 10)
        title = QLabel("Baymaxxing")
        title.setObjectName("appTitle")
        row.addWidget(title)
        row.addStretch(1)
        self.user_label = QLabel("Guest")
        self.user_label.setObjectName("userLabel")
        self.lang_button = QPushButton("বাংলা")  # S3-10 language switch
        self.lang_button.clicked.connect(self._toggle_language)
        self.login_button = QPushButton("Login")
        self.login_button.clicked.connect(self._on_login_button)
        row.addWidget(self.user_label)
        row.addWidget(self.lang_button)
        row.addWidget(self.login_button)
        return header

    def _populate(self):
        real_screens = {
            "dashboard": self.dashboard_screen,  # S2-04 + S2-05
            "login": self.login_page,          # S2-03 page, S2-06 wiring
            "locations": self.locations_screen,  # S2-09
            "profile": self.profile_screen,      # S2-07
            "advisory": self.advisory_screen,    # S3-06
            "diary": self.diary_screen,          # S3-08
            "summary": self.summary_screen,      # S3-09
            "settings": self.settings_screen,    # S4-01
            "forecast": self.forecast_screen,    # S3-04
            "planner": self.planner_screen,      # S3-07
            "history": self.history_screen,      # S3-11
            "admin": self.admin_screen,          # OPT-01
        }
        for i, spec in enumerate(SCREENS):
            self._specs[spec.key] = spec
            self._index_by_key[spec.key] = i
            label = spec.title + ("  (login)" if spec.requires_login else "")
            self.sidebar.addItem(QListWidgetItem(label))
            # Real screens replace their placeholder; the rest use spec.build()
            screen = real_screens.get(spec.key) or spec.build()
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setWidget(screen)
            self.stack.addWidget(scroll)

    def _on_row_changed(self, row: int):
        if row >= 0:
            self.navigate_to(SCREENS[row].key)

    def navigate_to(self, key: str):
        """Single entry point for navigation - screens/controllers call this."""
        spec = self._specs[key]
        # Navigating to a public screen abandons a pending private
        # redirect (guest changed their mind instead of logging in).
        if key != "login" and not spec.requires_login:
            self._pending_key = None
        # S2-03 / FR-01: private screens are for registered users only
        if spec.requires_login and not self.session.is_registered:
            self._pending_key = key
            QMessageBox.information(
                self,
                self.translator.text("common.login_required_title", self.language),
                self.translator.text("common.login_required_body", self.language))
            key = "login"
            spec = self._specs[key]
        elif key == "admin" and not self._is_admin():
            # OPT-01: registered is not enough; admin role required.
            QMessageBox.warning(
                self,
                self.translator.text("nav.admin", self.language),
                self.translator.text("main.admin_only_body", self.language))
            key = "dashboard"
            spec = self._specs[key]
        row = self._index_by_key[key]
        # Keep sidebar and stack in step without re-entering navigate_to.
        self.sidebar.blockSignals(True)
        self.sidebar.setCurrentRow(row)
        self.sidebar.blockSignals(False)
        self.stack.setCurrentIndex(row)
        self._refresh_screen(key)
        label = self.translator.text(f"nav.{key}", self.language)
        self.statusBar().showMessage(
            spec.title if label == f"nav.{key}" else label, 3000)

    def current_key(self) -> str:
        return SCREENS[self.stack.currentIndex()].key

    def _select_dashboard_location(self, location_id: int):
        # Shared selection (S2-04): no fetch until dashboard is shown.
        self.dashboard_screen.set_selected_location(location_id, fetch=False)

    def _refresh_screen(self, key: str):
        if key == "dashboard":
            self.dashboard_screen.refresh_if_stale()
        elif key == "profile":
            self.profile_screen.refresh()
        elif key == "locations":
            self.locations_screen.refresh()
        elif key == "advisory":
            self.advisory_screen.refresh()
        elif key == "diary":
            self.diary_screen.refresh()
        elif key == "summary":
            self.summary_screen.refresh()
        elif key == "settings":
            self.settings_screen.refresh()
        elif key == "admin":
            self.admin_screen.refresh()
        elif key == "forecast":
            self.forecast_screen.set_location(
                self.dashboard_screen.selected_location())
        elif key == "history":
            self.history_screen.set_location(
                self.dashboard_screen.selected_location())
        elif key == "planner":
            self.planner_screen.set_location(
                self.dashboard_screen.selected_location())
            self.forecast_screen.set_location(
                self.dashboard_screen.selected_location())
            forecast = self.forecast_screen.forecast
            if forecast is not None and forecast.location_id == \
                    self.planner_screen.location.location_id:
                self.planner_screen.set_forecast(forecast)

    # ---- auth (S2-06) wired into the S2-03 session ------------------------
    def _session_user(self, user) -> CurrentUser:
        # OPT-01: carry the admin role into the UI session.
        role = Role.ADMIN if self.admin_service.is_admin(user) else Role.USER
        return CurrentUser(user_id=user.user_id, name=user.name, role=role)

    def _is_admin(self) -> bool:
        return (self.session.user is not None
                and self.session.user.role is Role.ADMIN) or \
            self.admin_service.is_admin(self.auth_service.current_user)

    def _auth_succeeded(self, user, apply_saved_language: bool = False):
        self.login_page.show_error("")
        self.login_page.password.clear()
        self.login_page.confirm.clear()
        if apply_saved_language:
            # Login: restore the language saved on the account.
            if normalize_language(user.language) != self.language:
                # Account language applies, but must not overwrite the
                # guest/device preference restored on logout.
                self.set_language(user.language, device=False)
        else:
            # Register: the new account adopts the current language.
            self._save_language()
        self.session.login(self._session_user(user))
        target, self._pending_key = self._pending_key or "dashboard", None
        self.navigate_to(target)
        self.statusBar().showMessage(
            self.translator.text("common.logged_in_as", self.language,
                                 name=user.name), 5000)

    def _do_login(self, email: str, password: str):
        try:
            user = self.auth_service.login(email, password)
        except AuthError as error:
            self.login_page.password.clear()
            self.login_page.show_error(str(error))
            return
        self._auth_succeeded(user, apply_saved_language=True)

    def _do_register(self, name: str, email: str, password: str):
        # Confirm-password match is checked in LoginPage before emitting.
        try:
            user = self.auth_service.register(name, email, password)
        except AuthError as error:
            self.login_page.clear_passwords()
            self.login_page.show_error(str(error))
            return
        self._auth_succeeded(user)

    def _prompt_login_for_settings(self):
        self._pending_key = "settings"
        self.navigate_to("login")

    def _account_deleted(self):
        # S4-01: account gone -> back to guest mode on the dashboard.
        self._pending_key = None
        self.login_page.clear_all()
        self.session.logout()
        self._restore_guest_language()
        self.navigate_to("dashboard")
        self.statusBar().showMessage(
            self.translator.text("settings.deleted", self.language), 5000)

    def _prompt_login_for_locations(self):
        self._pending_key = "locations"
        self.navigate_to("login")

    # ---- session / guest handling (S2-03) --------------------------------
    def _restore_guest_language(self):
        if self.language != self._guest_language:
            self.set_language(self._guest_language, persist=False)

    def _continue_as_guest(self):
        self.auth_service.logout()
        self._pending_key = None
        self.login_page.clear_passwords()
        self.session.continue_as_guest()
        self._restore_guest_language()
        self.navigate_to("dashboard")

    def _on_login_button(self):
        if self.session.is_registered:      # shown as "Logout" when logged in
            self.auth_service.logout()
            self._pending_key = None
            self.login_page.clear_passwords()
            self.session.logout()
            self._restore_guest_language()
            if self._specs[self.current_key()].requires_login:
                self.navigate_to("dashboard")
            else:
                self._refresh_screen(self.current_key())
        else:
            self.navigate_to("login")

    def _refresh_session_ui(self, refresh_screens: bool = True):
        t, lang = self.translator, self.language
        self.user_label.setText(
            self.session.display_name if self.session.is_registered
            else t.text("common.guest", lang))
        if self.session.is_registered:
            self.login_button.setText(t.text("common.logout", lang))
            self.statusBar().showMessage(
                t.text("common.logged_in_as", lang, name=self.session.display_name))
        else:
            self.login_button.setText(t.text("common.login", lang))
            self.statusBar().showMessage(t.text("common.guest_mode", lang))
        user_id = (self.auth_service.current_user.user_id
                   if self.auth_service.current_user else None)
        if refresh_screens and hasattr(self, "profile_screen") \
                and user_id != self._session_user_id:
            # User changed: no form/message/draft state may leak.
            for screen in (self.diary_screen, self.profile_screen,
                           self.locations_screen, self.settings_screen,
                           self.admin_screen, self.advisory_screen):
                screen.reset_transient()
        if refresh_screens:
            self._session_user_id = user_id
        if refresh_screens and hasattr(self, "profile_screen"):
            self.profile_screen.refresh()
            self.locations_screen.refresh()
            self.advisory_screen.refresh()
            self.diary_screen.refresh()
            self.summary_screen.refresh()
            self.settings_screen.refresh()
            self.admin_screen.refresh()
        # OPT-01: the Admin Panel entry is only shown to admins.
        if "admin" in self._index_by_key:
            self.sidebar.item(self._index_by_key["admin"]).setHidden(
                not self._is_admin())

    def closeEvent(self, event):
        if self._repository is not None:
            self._repository.close()
        super().closeEvent(event)
