"""S2-07: Health Profile screen (7 profiles, voluntary and deletable)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..domain.models import ProfileType
from ..services.auth_service import AuthService
from ..services.profile_service import PROFILE_LABELS, ProfileError, ProfileService
from ..services.translator import Translator, normalize_language


class ProfileScreen(QWidget):
    def __init__(
        self,
        profile_service: ProfileService,
        auth_service: AuthService,
        parent=None,
    ):
        super().__init__(parent)
        self._profiles = profile_service
        self._auth = auth_service
        self._translator = Translator()
        self._language = "en"
        self._message: tuple[str, object, bool] | None = None
        self._dirty = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self.heading_label = QLabel("Health Profile")
        heading = self.heading_label
        heading.setObjectName("screenTitle")
        layout.addWidget(heading)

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
        self.current_label = QLabel("No profile saved yet.")
        self.profile_combo = QComboBox()
        for profile_type in ProfileType:
            self.profile_combo.addItem(PROFILE_LABELS[profile_type], profile_type)
        self.save_button = QPushButton("Save profile")
        self.save_button.clicked.connect(self._do_save)
        self.delete_button = QPushButton("Delete profile")
        self.delete_button.clicked.connect(self._do_delete)
        form.addRow("Current profile", self.current_label)
        form.addRow("Choose profile", self.profile_combo)
        form.addRow("", self.save_button)
        form.addRow("", self.delete_button)
        layout.addWidget(card)
        self.note_label = QLabel(
            "Your profile is optional. It only adjusts the health advice "
            "shown to you, and you can change or delete it at any time.")
        self.note_label.setWordWrap(True)
        layout.addWidget(self.note_label)
        layout.addStretch(1)
        self.profile_combo.activated.connect(
            lambda _i: setattr(self, '_dirty', True))

    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def _profile_text(self, profile_type) -> str:
        return self._t(f"profile_type.{profile_type.value}")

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
        if key == "profile.saved":
            text = self._t(key, profile=self._profile_text(values["profile"]))
        elif key:
            text = self._t(key, **values)
        else:
            text = self._translator.error_text(str(values), self._language)
        self._show(text, is_error=is_error, remember=False)

    def set_language(self, language: str, translator=None) -> None:
        """S3-10: translate labels, profile names and messages,
        keeping any unsaved combo choice."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        self.heading_label.setText(self._t("nav.profile"))
        for field, key in ((self.current_label, "profile.current"),
                           (self.profile_combo, "profile.choose")):
            label = self._form.labelForField(field)
            if label is not None:
                label.setText(self._t(key))
        for index in range(self.profile_combo.count()):
            self.profile_combo.setItemText(
                index, self._profile_text(
                    self.profile_combo.itemData(index)))
        self.save_button.setText(self._t("profile.save"))
        self.delete_button.setText(self._t("profile.delete"))
        self.note_label.setText(self._t("profile.note"))
        chosen = self.profile_combo.currentData()
        self.refresh()
        index = self.profile_combo.findData(chosen)
        if index >= 0:
            self.profile_combo.setCurrentIndex(index)
        if self._message is not None:
            self._render_message()

    def reset_transient(self) -> None:
        self._message = None
        self.message_label.setText('')
        self.message_label.hide()
        self._dirty = False
        self.profile_combo.setCurrentIndex(0)

    def refresh(self) -> None:
        user = self._auth.current_user
        if user is None:
            self.current_label.setText(self._t("profile.login_prompt"))
            self.save_button.setEnabled(False)
            self.delete_button.setEnabled(False)
            return
        self.save_button.setEnabled(True)
        profile = self._profiles.get_profile(user)
        if profile is None:
            self.current_label.setText(self._t("profile.none_saved"))
            self.delete_button.setEnabled(False)
        else:
            self.current_label.setText(self._profile_text(profile.profile_type))
            if not self._dirty:
                index = self.profile_combo.findData(profile.profile_type)
                if index >= 0:
                    self.profile_combo.setCurrentIndex(index)
            self.delete_button.setEnabled(True)

    def _do_save(self) -> None:
        try:
            profile = self._profiles.set_profile(
                self._auth.current_user, self.profile_combo.currentData()
            )
        except ProfileError as error:
            self._show(str(error), is_error=True)
            return
        self._dirty = False
        self.refresh()
        self._show_key("profile.saved", profile=profile.profile_type)

    def _do_delete(self) -> None:
        try:
            removed = self._profiles.delete_profile(self._auth.current_user)
        except ProfileError as error:
            self._show(str(error), is_error=True)
            return
        self._dirty = False
        self.refresh()
        self._show_key("profile.deleted" if removed else "profile.none_to_delete")
