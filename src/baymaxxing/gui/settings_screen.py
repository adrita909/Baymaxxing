"""Settings screen: S3-10 language switch + S4-01 account deletion.

Deleting the account cascades in SQLite (foreign keys) to the health
profile, diary entries and saved locations. The user must re-enter
their password in the confirmation dialog before anything is deleted;
a wrong password deletes nothing. The Bangla/English choice (S3-10)
is emitted as ``language_changed``; MainWindow applies and persists
it. Guests see a login prompt, never the
delete controls.
"""
from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QLabel,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..services.auth_service import AuthError, AuthService
from ..services.translator import Translator, normalize_language


class DeleteAccountDialog(QDialog):
    """Confirmation dialog that requires the account password."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Delete account")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            "This permanently deletes your account, health profile, "
            "exposure diary and saved locations.\n"
            "This cannot be undone. Enter your password to confirm."
        ))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Password")
        layout.addWidget(self.password_edit)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )
        ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok_button.setText("Delete account")
        ok_button.setObjectName("dangerButton")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def password(self) -> str:
        return self.password_edit.text()


class SettingsScreen(QWidget):
    language_changed = Signal(str)
    def __init__(
        self,
        auth_service: AuthService,
        on_account_deleted: Optional[Callable[[], None]] = None,
        on_login_required: Optional[Callable[[], None]] = None,
        translator: Translator | None = None,
        language: str = "en",
        parent=None,
    ):
        super().__init__(parent)
        self._translator = translator or Translator()
        self._language = normalize_language(language)
        self._auth = auth_service
        self._on_account_deleted = on_account_deleted
        self._on_login_required = on_login_required

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self.heading_label = QLabel("Settings")
        self.heading_label.setObjectName("screenTitle")
        layout.addWidget(self.heading_label)

        # ---- S3-10: Bangla/English language switch ------------------
        self.language_label = QLabel()
        self.language_help_label = QLabel()
        self.language_help_label.setWordWrap(True)
        self.english_button = QPushButton()
        self.bangla_button = QPushButton()
        group = QButtonGroup(self)
        group.setExclusive(True)
        for button, code in ((self.english_button, "en"),
                             (self.bangla_button, "bn")):
            button.setCheckable(True)
            group.addButton(button)
            button.clicked.connect(
                lambda _checked=False, c=code: self._choose_language(c))
        language_buttons = QHBoxLayout()
        language_buttons.addWidget(self.english_button)
        language_buttons.addWidget(self.bangla_button)
        language_buttons.addStretch(1)
        layout.addWidget(self.language_label)
        layout.addWidget(self.language_help_label)
        layout.addLayout(language_buttons)

        self.message_label = QLabel("")
        self.message_label.setObjectName("messageLabel")
        self.message_label.setWordWrap(True)
        self.message_label.hide()
        layout.addWidget(self.message_label)

        card = QFrame()
        card.setObjectName("card")
        form = QFormLayout(card)
        self.account_label = QLabel("")
        form.addRow("Account", self.account_label)
        self.login_button = QPushButton("Log in")
        self.login_button.clicked.connect(self._do_login)
        form.addRow("", self.login_button)
        self.delete_button = QPushButton("Delete account and personal records")
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.clicked.connect(self._confirm_delete)
        form.addRow("", self.delete_button)
        layout.addWidget(card)
        note = QLabel(
            "Deleting your account permanently removes your health "
            "profile, exposure diary and saved locations. "
            "Public AQI data is not personal and stays."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        self.set_language(self._language)
        self.refresh()

    @property
    def language(self) -> str:
        return self._language

    def _choose_language(self, language: str) -> None:
        self.set_language(language)
        self.language_changed.emit(self._language)

    def set_language(self, language: str) -> None:
        """Update language texts/selection without emitting."""
        self._language = normalize_language(language)
        t, lang = self._translator, self._language
        self.heading_label.setText(t.text("settings.title", lang))
        self.language_label.setText(t.text("settings.language", lang))
        self.language_help_label.setText(t.text("settings.language_help", lang))
        self.english_button.setText(t.text("settings.english", lang))
        self.bangla_button.setText(t.text("settings.bangla", lang))
        self.english_button.setChecked(lang == "en")
        self.bangla_button.setChecked(lang == "bn")

    def _show(self, text: str, is_error: bool = False) -> None:
        self.message_label.setText(text)
        self.message_label.setProperty("error", is_error)
        self.message_label.style().unpolish(self.message_label)
        self.message_label.style().polish(self.message_label)
        self.message_label.show()

    def refresh(self) -> None:
        user = self._auth.current_user
        if user is None:
            self.account_label.setText("You are browsing as a guest.")
            self.login_button.show()
            self.delete_button.hide()
        else:
            self.account_label.setText(f"{user.name} ({user.email})")
            self.login_button.hide()
            self.delete_button.show()

    def _do_login(self) -> None:
        if self._on_login_required is not None:
            self._on_login_required()

    def delete_account(self, password: str) -> bool:
        """Delete after password check; False (with message) on failure."""
        user = self._auth.current_user
        if user is None:
            self._show("Please log in first.", is_error=True)
            return False
        try:
            self._auth.delete_account(user, password)
        except AuthError as error:
            self._show(str(error), is_error=True)
            return False
        self.refresh()
        self._show("Your account and personal records have been deleted.")
        if self._on_account_deleted is not None:
            self._on_account_deleted()
        return True

    def _confirm_delete(self) -> None:
        dialog = DeleteAccountDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.delete_account(dialog.password())
