"""Main window: header + sidebar navigation + stacked content area."""
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..data.repository import DatabaseRepository
from ..providers.open_meteo import OpenMeteoProvider
from ..services.advisory_service import HealthAdvisoryService
from ..services.aqi_service import AQIService
from ..services.auth_service import AuthError, AuthService
from ..services.diary_service import ExposureDiaryService
from ..services.location_service import LocationService
from ..services.profile_service import ProfileService
from ..services.session import CurrentUser, Session
from .advisory_screen import AdvisoryScreen
from .dashboard_screen import DashboardScreen
from .diary_screen import DiaryScreen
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
                 aqi_service: AQIService | None = None):
        super().__init__()
        self.setWindowTitle("Baymaxxing - AQI Tracking, Prediction and Health Advisory")
        self.resize(1100, 700)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(STYLESHEET)

        # S2-03: the app always starts as a guest. Session is the UI
        # session; AuthService (S2-06) owns the real account check and
        # the two are kept in sync on login/register/logout.
        self.session = session or Session()
        self._repository = None
        if auth_service is None:
            self._repository = DatabaseRepository(db_path)
            self._repository.initialise_schema()
            auth_service = AuthService(self._repository)
        self.auth_service = auth_service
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
        self.diary_service = ExposureDiaryService(repository)
        self._pending_key = None  # private screen a guest asked for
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
        )
        self.locations_screen = LocationsScreen(
            self.location_service, self.auth_service,
            on_login_required=self._prompt_login_for_locations,
            on_location_selected=self._select_dashboard_location,
        )

        self._populate()
        self.sidebar.currentRowChanged.connect(self._on_row_changed)
        self.session.subscribe(lambda _s: self._refresh_session_ui())
        if self.auth_service.current_user is not None and self.session.is_guest:
            user = self.auth_service.current_user
            self.session.login(CurrentUser(user_id=user.user_id, name=user.name))
        self._refresh_session_ui()
        self.navigate_to("dashboard")

    @property
    def logged_in(self) -> bool:
        """Kept so older code that reads window.logged_in still works."""
        return self.session.is_registered

    @property
    def current_user(self):
        return self.auth_service.current_user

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
        self.lang_button = QPushButton("EN")  # real switch: S3-10
        self.lang_button.setToolTip("Language switch (Bangla/English) - coming in Sprint 3")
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
        }
        for i, spec in enumerate(SCREENS):
            self._specs[spec.key] = spec
            self._index_by_key[spec.key] = i
            label = spec.title + ("  (login)" if spec.requires_login else "")
            self.sidebar.addItem(QListWidgetItem(label))
            # Real screens replace their placeholder; the rest use spec.build()
            self.stack.addWidget(real_screens.get(spec.key) or spec.build())

    def _on_row_changed(self, row: int):
        if row >= 0:
            self.navigate_to(SCREENS[row].key)

    def navigate_to(self, key: str):
        """Single entry point for navigation - screens/controllers call this."""
        spec = self._specs[key]
        # S2-03 / FR-01: private screens are for registered users only
        if spec.requires_login and not self.session.is_registered:
            self._pending_key = key
            QMessageBox.information(
                self, "Login required",
                "This feature is for registered users. Please log in or register.\n"
                "You can keep using AQI, forecast, advice and planner as a guest.")
            key = "login"
            spec = self._specs[key]
        row = self._index_by_key[key]
        # Keep sidebar and stack in step without re-entering navigate_to.
        self.sidebar.blockSignals(True)
        self.sidebar.setCurrentRow(row)
        self.sidebar.blockSignals(False)
        self.stack.setCurrentIndex(row)
        self._refresh_screen(key)
        self.statusBar().showMessage(spec.title, 3000)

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

    # ---- auth (S2-06) wired into the S2-03 session ------------------------
    def _auth_succeeded(self, user):
        self.login_page.show_error("")
        self.login_page.password.clear()
        self.login_page.confirm.clear()
        self.session.login(CurrentUser(user_id=user.user_id, name=user.name))
        target, self._pending_key = self._pending_key or "dashboard", None
        self.navigate_to(target)
        self.statusBar().showMessage(f"Logged in as {user.name}", 5000)

    def _do_login(self, email: str, password: str):
        try:
            user = self.auth_service.login(email, password)
        except AuthError as error:
            self.login_page.password.clear()
            self.login_page.show_error(str(error))
            return
        self._auth_succeeded(user)

    def _do_register(self, name: str, email: str, password: str):
        # Confirm-password match is checked in LoginPage before emitting.
        try:
            user = self.auth_service.register(name, email, password)
        except AuthError as error:
            self.login_page.show_error(str(error))
            return
        self._auth_succeeded(user)

    def _prompt_login_for_settings(self):
        self._pending_key = "settings"
        self.navigate_to("login")

    def _account_deleted(self):
        # S4-01: account gone -> back to guest mode on the dashboard.
        self._pending_key = None
        self.session.logout()
        self.navigate_to("dashboard")
        self.statusBar().showMessage(
            "Your account and personal records have been deleted.", 5000)

    def _prompt_login_for_locations(self):
        self._pending_key = "locations"
        self.navigate_to("login")

    # ---- session / guest handling (S2-03) --------------------------------
    def _continue_as_guest(self):
        self.auth_service.logout()
        self._pending_key = None
        self.session.continue_as_guest()
        self.navigate_to("dashboard")

    def _on_login_button(self):
        if self.session.is_registered:      # shown as "Logout" when logged in
            self.auth_service.logout()
            self._pending_key = None
            self.session.logout()
            if self._specs[self.current_key()].requires_login:
                self.navigate_to("dashboard")
            else:
                self._refresh_screen(self.current_key())
        else:
            self.navigate_to("login")

    def _refresh_session_ui(self):
        self.user_label.setText(self.session.display_name)
        if self.session.is_registered:
            self.login_button.setText("Logout")
            self.statusBar().showMessage(f"Logged in as {self.session.display_name}")
        else:
            self.login_button.setText("Login")
            self.statusBar().showMessage("Guest mode - AQI data not loaded yet")
        if hasattr(self, "profile_screen"):
            self.profile_screen.refresh()
            self.locations_screen.refresh()
            self.advisory_screen.refresh()
            self.diary_screen.refresh()
            self.summary_screen.refresh()
            self.settings_screen.refresh()

    def closeEvent(self, event):
        if self._repository is not None:
            self._repository.close()
        super().closeEvent(event)
