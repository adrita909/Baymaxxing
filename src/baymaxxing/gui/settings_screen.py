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

    def __init__(self, parent=None, translator: Translator | None = None,
                 language: str = "en"):
        super().__init__(parent)
        t = translator or Translator()
        lang = normalize_language(language)
        self.setWindowTitle(t.text("settings.delete_title", lang))
        layout = QVBoxLayout(self)
        body_label = QLabel(t.text("settings.delete_body", lang))
        body_label.setWordWrap(True)
        layout.addWidget(body_label)
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText(t.text("login.password", lang))
        layout.addWidget(self.password_edit)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Ok
        )
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(
            t.text("common.cancel", lang))
        ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok_button.setText(t.text("settings.delete_title", lang))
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
        self._message: tuple[str, object, bool] | None = None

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
        self.message_label.setText('')
        self.message_label.hide()
        layout.addWidget(self.message_label)

        card = QFrame()
        card.setObjectName("card")
        form = QFormLayout(card)
        self._form = form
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
        self.note_label = QLabel(
            "Deleting your account permanently removes your health "
            "profile, exposure diary and saved locations. "
            "Public AQI data is not personal and stays.")
        self.note_label.setWordWrap(True)
        layout.addWidget(self.note_label)
        layout.addStretch(1)
        self.set_language(self._language)
        self.refresh()

    @property
    def language(self) -> str:
        return self._language

    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def _choose_language(self, language: str) -> None:
        self.set_language(language)
        self._show_key("settings.saved")
        self.language_changed.emit(self._language)

    def set_language(self, language: str,
                     translator: Translator | None = None) -> None:
        """Update language texts/selection without emitting."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        t, lang = self._translator, self._language
        self.heading_label.setText(t.text("settings.title", lang))
        self.language_label.setText(t.text("settings.language", lang))
        self.language_help_label.setText(t.text("settings.language_help", lang))
        self.english_button.setText(t.text("settings.english", lang))
        self.bangla_button.setText(t.text("settings.bangla", lang))
        self.english_button.setChecked(lang == "en")
        self.bangla_button.setChecked(lang == "bn")
        label = self._form.labelForField(self.account_label)
        if label is not None:
            label.setText(self._t("settings.account"))
        self.login_button.setText(self._t("settings.log_in"))
        self.delete_button.setText(self._t("settings.delete_button"))
        self.note_label.setText(self._t("settings.delete_note"))
        self.refresh()
        if self._message is not None:
            self._render_message()

    def _show(self, text: str, is_error: bool = False,
              remember: bool = True) -> None:
        if remember:
            self._message = ("", text, is_error)
        self.message_label.setText(text)
        self.message_label.setProperty("error", is_error)
        self.message_label.style().unpolish(self.message_label)
        self.message_label.style().polish(self.message_label)
        self.message_label.show()

    def _show_key(self, key: str, is_error: bool = False, **values) -> None:
        self._message = (key, values, is_error)
        self._render_message()

    def _render_message(self) -> None:
        key, values, is_error = self._message
        text = (self._t(key, **values) if key else
                self._translator.error_text(str(values), self._language))
        self._show(text, is_error=is_error, remember=False)

    def reset_transient(self) -> None:
        self._message = None
        self.message_label.setText('')
        self.message_label.hide()

    def refresh(self) -> None:
        user = self._auth.current_user
        if user is None:
            self.account_label.setText(self._t("settings.guest_account"))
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
            self._show_key("settings.login_first", is_error=True)
            return False
        try:
            self._auth.delete_account(user, password)
        except AuthError as error:
            self._show(str(error), is_error=True)
            return False
        self.refresh()
        self._show_key("settings.deleted")
        if self._on_account_deleted is not None:
            self._on_account_deleted()
        return True

    def _confirm_delete(self) -> None:
        dialog = DeleteAccountDialog(self, self._translator, self._language)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.delete_account(dialog.password())
