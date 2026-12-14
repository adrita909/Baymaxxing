"""Main window: header + sidebar navigation + stacked content area."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QPushButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from .screens import SCREENS, ScreenSpec
from .styles import STYLESHEET


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Baymaxxing - AQI Tracking, Prediction and Health Advisory")
        self.resize(1100, 700)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(STYLESHEET)

        self.logged_in = False  # replaced by real auth in S2-06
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

        self._populate()
        self.sidebar.currentRowChanged.connect(self._on_row_changed)
        self.statusBar().showMessage("Guest mode - AQI data not loaded yet")
        self.navigate_to("dashboard")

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
        self.login_button.clicked.connect(lambda: self.navigate_to("login"))
        row.addWidget(self.lang_button)
        row.addWidget(self.login_button)
        return header

    def _populate(self):
        for i, spec in enumerate(SCREENS):
            self._specs[spec.key] = spec
            self._index_by_key[spec.key] = i
            label = spec.title + ("  (login)" if spec.requires_login else "")
            self.sidebar.addItem(QListWidgetItem(label))
            self.stack.addWidget(spec.build())

    def _on_row_changed(self, row: int):
        if row >= 0:
            self.stack.setCurrentIndex(row)

    def navigate_to(self, key: str):
        """Single entry point for navigation - screens/controllers call this."""
        row = self._index_by_key[key]
        self.sidebar.setCurrentRow(row)
        self.statusBar().showMessage(self._specs[key].title, 3000)

    def current_key(self) -> str:
        return SCREENS[self.stack.currentIndex()].key
