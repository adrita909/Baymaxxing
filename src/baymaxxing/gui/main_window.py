"""Main window: header + sidebar navigation + stacked content area."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..services.session import Session
from .login_page import LoginPage
from .screens import SCREENS, ScreenSpec
from .styles import STYLESHEET


class MainWindow(QMainWindow):
    def __init__(self, session: Session | None = None):
        super().__init__()
        self.setWindowTitle("Baymaxxing - AQI Tracking, Prediction and Health Advisory")
        self.resize(1100, 700)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(STYLESHEET)

        # S2-03: the app always starts as a guest. Real login comes in S2-06.
        self.session = session or Session()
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
        self.login_page.guest_requested.connect(self._continue_as_guest)

        self._populate()
        self.sidebar.currentRowChanged.connect(self._on_row_changed)
        self.session.subscribe(lambda _s: self._refresh_session_ui())
        self._refresh_session_ui()
        self.navigate_to("dashboard")

    @property
    def logged_in(self) -> bool:
        """Kept so older code that reads window.logged_in still works."""
        return self.session.is_registered

    def _build_header(self) -> QWidget:
        header = QWidget()
        header.setObjectName("header")
        row = QHBoxLayout(header)
        row.setContentsMargins(20, 10, 20, 10)
        title = QLabel("Baymaxxing")
        title.setObjectName("appTitle")
        row.addWidget(title)
        row.addStretch(1)
        self.lang_button = QPushButton("EN")  # real switch: S3-10
        self.lang_button.setToolTip("Language switch (Bangla/English) - coming in Sprint 3")
        self.login_button = QPushButton("Login")
        self.login_button.clicked.connect(self._on_login_button)
        row.addWidget(self.lang_button)
        row.addWidget(self.login_button)
        return header

    def _populate(self):
        for i, spec in enumerate(SCREENS):
            self._specs[spec.key] = spec
            self._index_by_key[spec.key] = i
            label = spec.title + ("  (login)" if spec.requires_login else "")
            self.sidebar.addItem(QListWidgetItem(label))
            # The login screen uses the real LoginPage (S2-03); others use spec.build()
            widget = self.login_page if spec.key == "login" else spec.build()
            self.stack.addWidget(widget)

    def _on_row_changed(self, row: int):
        if row < 0:
            return
        spec = SCREENS[row]
        # S2-03 / FR-01: private screens are for registered users only
        if spec.requires_login and not self.session.is_registered:
            QMessageBox.information(
                self, "Login required",
                "This feature is for registered users. Please log in or register.\n"
                "You can keep using AQI, forecast, advice and planner as a guest.")
            self.navigate_to("login")
            return
        self.stack.setCurrentIndex(row)

    def navigate_to(self, key: str):
        """Single entry point for navigation - screens/controllers call this."""
        row = self._index_by_key[key]
        self.sidebar.setCurrentRow(row)
        self.statusBar().showMessage(self._specs[key].title, 3000)

    def current_key(self) -> str:
        return SCREENS[self.stack.currentIndex()].key

    # ---- session / guest handling (S2-03) --------------------------------
    def _continue_as_guest(self):
        self.session.continue_as_guest()
        self.navigate_to("dashboard")

    def _on_login_button(self):
        if self.session.is_registered:      # shown as "Logout" when logged in
            self.session.logout()
            self.navigate_to("dashboard")
        else:
            self.navigate_to("login")

    def _refresh_session_ui(self):
        if self.session.is_registered:
            self.login_button.setText("Logout")
            self.statusBar().showMessage(f"Logged in as {self.session.display_name}")
        else:
            self.login_button.setText("Login")
            self.statusBar().showMessage("Guest mode - AQI data not loaded yet")
