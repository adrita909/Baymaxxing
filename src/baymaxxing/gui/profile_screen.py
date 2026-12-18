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
        self.message_label.hide()
        layout.addWidget(self.message_label)

        card = QFrame()
        card.setObjectName("card")
        form = QFormLayout(card)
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
        layout.addWidget(QLabel(
            "Your profile is optional. It only adjusts the health advice "
            "shown to you, and you can change or delete it at any time."
        ))
        layout.addStretch(1)

    def _show(self, text: str, is_error: bool = False) -> None:
        self.message_label.setText(text)
        self.message_label.setProperty("error", is_error)
        self.message_label.style().unpolish(self.message_label)
        self.message_label.style().polish(self.message_label)
        self.message_label.show()


    def set_language(self, language: str, translator=None) -> None:
        """S4-06 usability fix: heading follows Bangla/English choice."""
        if translator is not None:
            self.heading_label.setText(translator.text("nav.profile", language))

    def refresh(self) -> None:
        user = self._auth.current_user
        if user is None:
            self.current_label.setText("Log in to set your health profile.")
            self.save_button.setEnabled(False)
            self.delete_button.setEnabled(False)
            return
        self.save_button.setEnabled(True)
        profile = self._profiles.get_profile(user)
        if profile is None:
            self.current_label.setText("No profile saved yet.")
            self.delete_button.setEnabled(False)
        else:
            self.current_label.setText(PROFILE_LABELS[profile.profile_type])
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
        self.refresh()
        self._show(f"Profile saved: {PROFILE_LABELS[profile.profile_type]}.")

    def _do_delete(self) -> None:
        try:
            removed = self._profiles.delete_profile(self._auth.current_user)
        except ProfileError as error:
            self._show(str(error), is_error=True)
            return
        self.refresh()
        self._show("Profile deleted." if removed else "No profile to delete.")
