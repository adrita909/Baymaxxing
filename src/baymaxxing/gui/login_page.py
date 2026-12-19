"""Login / Register page, styled like the S1-06 Figma screen (S2-03, S2-06).

Has Login and Register tabs and a 'Continue as Guest' option.
It only emits signals; MainWindow wires them to AuthService (S2-06).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from ..services.translator import Translator, normalize_language
from . import theme

QSS = f"""
#LoginPage {{ background: {theme.PAGE_BG}; }}
#PageTitle {{ font-size: 22px; font-weight: 700; }}
#Caption {{ color: {theme.MUTED}; font-size: 11px; }}
#Card {{ background: white; border: 1px solid {theme.BORDER}; border-radius: 8px; }}
#Card QLineEdit {{
    border: 1px solid {theme.BORDER}; border-radius: 6px;
    padding: 8px 10px; background: white; font-size: 13px;
}}
#Card QLineEdit:focus {{ border: 1px solid {theme.TEAL}; }}
#Tab {{
    border: 1px solid {theme.BORDER}; border-radius: 13px; background: white;
    padding: 3px 12px; font-size: 12px; font-weight: 600;
}}
#Tab:checked {{ background: {theme.TEAL_LIGHT}; border: 1px solid {theme.TEAL}; }}
#Primary {{
    background: {theme.TEAL}; color: white; border: none; border-radius: 6px;
    padding: 9px; font-weight: 700; font-size: 13px;
}}
#Primary:hover {{ background: #185A72; }}
#Guest {{
    background: transparent; color: {theme.TEAL}; border: 1px solid {theme.TEAL};
    border-radius: 6px; padding: 8px; font-weight: 600; font-size: 13px;
}}
#Guest:hover {{ background: {theme.TEAL_LIGHT}; }}
#Hint {{ color: {theme.MUTED}; font-size: 11px; }}
#Error {{ color: {theme.ERROR}; font-size: 11px; }}
"""


class LoginPage(QWidget):
    login_requested = Signal(str, str)            # email, password
    register_requested = Signal(str, str, str)    # name, email, password
    guest_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("LoginPage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(QSS)

        self._translator = Translator()
        self._language = "en"
        self._register_mode = False
        self._error: tuple[str, str] = ("", "")  # (i18n key, raw text)
        self.heading_label = QLabel("Login / Register")
        title = self.heading_label
        title.setObjectName("PageTitle")
        self.caption_label = QLabel("Trello S2-06 · FR-10")
        caption = self.caption_label
        caption.setObjectName("Caption")

        # --- card -------------------------------------------------
        card = QFrame()
        card.setObjectName("Card")
        card.setFixedWidth(302)

        self.login_tab = QPushButton("Login")
        self.register_tab = QPushButton("Register")
        for tab in (self.login_tab, self.register_tab):
            tab.setObjectName("Tab")
            tab.setCheckable(True)
            tab.setFixedHeight(26)
            tab.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_tab.setChecked(True)
        group = QButtonGroup(self)
        group.setExclusive(True)
        group.addButton(self.login_tab)
        group.addButton(self.register_tab)

        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        tabs.addWidget(self.login_tab)
        tabs.addWidget(self.register_tab)
        tabs.addStretch()

        self.name = QLineEdit(placeholderText="Full name")
        self.email = QLineEdit(placeholderText="Email")
        self.password = QLineEdit(placeholderText="Password")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm = QLineEdit(placeholderText="Confirm password")
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)

        self.submit_btn = QPushButton("Login")
        self.submit_btn.setObjectName("Primary")
        self.submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.error_label = QLabel("")
        self.error_label.setObjectName("Error")
        self.error_label.setWordWrap(True)
        self.hint_label = QLabel(
            "Passwords are salted-hashed. Validation messages appear here.")
        hint = self.hint_label
        hint.setObjectName("Hint")
        hint.setWordWrap(True)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(10)
        card_layout.addLayout(tabs)
        for w in (self.name, self.email, self.password, self.confirm,
                  self.submit_btn, self.error_label, hint):
            card_layout.addWidget(w)

        # --- guest option (S2-03) ----------------------------------
        self.guest_btn = QPushButton("Continue as Guest")
        self.guest_btn.setObjectName("Guest")
        self.guest_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.guest_btn.setFixedWidth(302)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(6)
        outer.addWidget(title)
        outer.addWidget(caption)
        outer.addSpacing(8)
        outer.addWidget(card)
        outer.addSpacing(6)
        outer.addWidget(self.guest_btn)
        outer.addStretch()

        self.login_tab.clicked.connect(lambda: self._set_mode(register=False))
        self.register_tab.clicked.connect(lambda: self._set_mode(register=True))
        self.submit_btn.clicked.connect(self._submit)
        self.guest_btn.clicked.connect(self.guest_requested.emit)
        self._set_mode(register=False)

    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def set_language(self, language: str, translator=None) -> None:
        """S3-10: translate title, tabs, placeholders and buttons."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        self.heading_label.setText(self._t("nav.login"))
        self.caption_label.setText(self._t("login.caption"))
        self.login_tab.setText(self._t("common.login"))
        self.register_tab.setText(self._t("login.register"))
        self.name.setPlaceholderText(self._t("login.full_name"))
        self.email.setPlaceholderText(self._t("login.email"))
        self.password.setPlaceholderText(self._t("login.password"))
        self.confirm.setPlaceholderText(self._t("login.confirm_password"))
        self.submit_btn.setText(self._t(
            "login.register" if self._register_mode else "common.login"))
        self.guest_btn.setText(self._t("login.guest"))
        self.hint_label.setText(self._t("login.hint"))
        self._render_error()

    def _render_error(self) -> None:
        key, raw = self._error
        self.error_label.setText(
            self._t(key) if key else
            self._translator.error_text(raw, self._language))

    def _set_mode(self, register: bool) -> None:
        self._register_mode = register
        self.name.setVisible(register)
        self.confirm.setVisible(register)
        self.submit_btn.setText(self._t(
            "login.register" if register else "common.login"))
        self.show_error("")

    def _submit(self) -> None:
        if self.register_tab.isChecked():
            if self.password.text() != self.confirm.text():
                self._error = ("login.passwords_mismatch", "")
                self.clear_passwords()
                self._render_error()
                return
            self.register_requested.emit(
                self.name.text(), self.email.text(), self.password.text())
        else:
            self.login_requested.emit(self.email.text(), self.password.text())

    def clear_passwords(self) -> None:
        self.password.clear()
        self.confirm.clear()

    def clear_all(self) -> None:
        self.name.clear()
        self.email.clear()
        self.clear_passwords()
        self.show_error("")

    def show_error(self, message: str) -> None:
        self._error = ("", message)
        self._render_error()
