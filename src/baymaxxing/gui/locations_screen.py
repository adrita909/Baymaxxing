"""S2-09: Locations screen with saved preferred locations.

Guests can browse the 36 division-grouped locations; saving one
prompts them to log in (the service enforces login as well).
"""
from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..services.auth_service import AuthService
from ..services.location_service import LocationError, LocationService


class LocationsScreen(QWidget):
    def __init__(
        self,
        location_service: LocationService,
        auth_service: AuthService,
        on_login_required: Optional[Callable[[], None]] = None,
        on_location_selected: Optional[Callable[[int], None]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self._locations = location_service
        self._auth = auth_service
        self._on_login_required = on_login_required
        self._on_location_selected = on_location_selected

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        heading = QLabel("Locations")
        heading.setObjectName("screenTitle")
        layout.addWidget(heading)

        self.message_label = QLabel("")
        self.message_label.setObjectName("messageLabel")
        self.message_label.setWordWrap(True)
        self.message_label.hide()
        layout.addWidget(self.message_label)

        columns = QHBoxLayout()

        all_card = QFrame()
        all_card.setObjectName("card")
        all_layout = QVBoxLayout(all_card)
        all_layout.addWidget(QLabel("<b>All locations by division</b>"))
        self.location_list = QListWidget()
        all_layout.addWidget(self.location_list)
        self.save_button = QPushButton("Save selected location")
        self.save_button.clicked.connect(self._do_save)
        all_layout.addWidget(self.save_button)
        columns.addWidget(all_card, 1)

        saved_card = QFrame()
        saved_card.setObjectName("card")
        saved_layout = QVBoxLayout(saved_card)
        saved_layout.addWidget(QLabel("<b>Saved locations</b>"))
        self.saved_list = QListWidget()
        saved_layout.addWidget(self.saved_list)
        self.remove_button = QPushButton("Remove selected saved location")
        self.remove_button.clicked.connect(self._do_remove)
        saved_layout.addWidget(self.remove_button)
        columns.addWidget(saved_card, 1)

        layout.addLayout(columns, 1)
        # S2-04: picking a location here also selects it on the dashboard.
        self.location_list.currentItemChanged.connect(self._emit_selection)
        self.saved_list.currentItemChanged.connect(self._emit_selection)

    def _emit_selection(self, current, _previous) -> None:
        if self._on_location_selected is None or current is None:
            return
        location_id = current.data(Qt.ItemDataRole.UserRole)
        if location_id is not None:
            self._on_location_selected(location_id)

    def _show(self, text: str, is_error: bool = False) -> None:
        self.message_label.setText(text)
        self.message_label.setProperty("error", is_error)
        self.message_label.style().unpolish(self.message_label)
        self.message_label.style().polish(self.message_label)
        self.message_label.show()

    @staticmethod
    def _selected_id(list_widget: QListWidget) -> int | None:
        item = list_widget.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def refresh(self) -> None:
        self.location_list.clear()
        for division, locations in self._locations.by_division().items():
            header = QListWidgetItem(division)
            header.setFlags(Qt.ItemFlag.NoItemFlags)
            font = header.font()
            font.setBold(True)
            header.setFont(font)
            header.setForeground(QColor("#124b5f"))
            self.location_list.addItem(header)
            for location in locations:
                item = QListWidgetItem(f"    {location.name}")
                item.setData(Qt.ItemDataRole.UserRole, location.location_id)
                self.location_list.addItem(item)

        self.saved_list.clear()
        user = self._auth.current_user
        if user is None:
            self.saved_list.addItem("Log in to save preferred locations.")
            self.remove_button.setEnabled(False)
            return
        saved = self._locations.saved_for(user)
        if not saved:
            self.saved_list.addItem("No saved locations yet.")
        for location in saved:
            item = QListWidgetItem(f"{location.name} ({location.division})")
            item.setData(Qt.ItemDataRole.UserRole, location.location_id)
            self.saved_list.addItem(item)
        self.remove_button.setEnabled(bool(saved))

    def _prompt_login(self) -> None:
        self._show("Please log in to save preferred locations.", is_error=True)
        if self._on_login_required is not None:
            self._on_login_required()

    def _do_save(self) -> None:
        if self._auth.current_user is None:
            self._prompt_login()
            return
        location_id = self._selected_id(self.location_list)
        if location_id is None:
            self._show("Select a location first.", is_error=True)
            return
        try:
            location = self._locations.save(self._auth.current_user, location_id)
        except LocationError as error:
            self._show(str(error), is_error=True)
            return
        self.refresh()
        self._show(f"Saved {location.name} to your preferred locations.")

    def _do_remove(self) -> None:
        if self._auth.current_user is None:
            self._prompt_login()
            return
        location_id = self._selected_id(self.saved_list)
        if location_id is None:
            self._show("Select a saved location first.", is_error=True)
            return
        try:
            location = self._locations.unsave(self._auth.current_user, location_id)
        except LocationError as error:
            self._show(str(error), is_error=True)
            return
        self.refresh()
        self._show(f"Removed {location.name} from your saved locations.")
