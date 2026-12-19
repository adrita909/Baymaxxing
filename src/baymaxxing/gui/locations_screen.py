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
from ..services.translator import Translator, normalize_language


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
        self._translator = Translator()
        self._language = "en"
        # (key, values, is_error) or ("", raw_text, is_error)
        self._message: tuple[str, object, bool] | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self.heading_label = QLabel("Locations")
        self.heading_label.setObjectName("screenTitle")
        layout.addWidget(self.heading_label)

        self.message_label = QLabel("")
        self.message_label.setObjectName("messageLabel")
        self.message_label.setWordWrap(True)
        self.message_label.setText('')
        self.message_label.hide()
        layout.addWidget(self.message_label)

        columns = QHBoxLayout()

        all_card = QFrame()
        all_card.setObjectName("card")
        all_layout = QVBoxLayout(all_card)
        self.all_label = QLabel("<b>All locations by division</b>")
        all_layout.addWidget(self.all_label)
        self.location_list = QListWidget()
        all_layout.addWidget(self.location_list)
        self.save_button = QPushButton("Save selected location")
        self.save_button.clicked.connect(self._do_save)
        all_layout.addWidget(self.save_button)
        columns.addWidget(all_card, 1)

        saved_card = QFrame()
        saved_card.setObjectName("card")
        saved_layout = QVBoxLayout(saved_card)
        self.saved_label = QLabel("<b>Saved locations</b>")
        saved_layout.addWidget(self.saved_label)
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

    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def set_language(self, language: str, translator=None) -> None:
        """S3-10: translate heading/buttons/lists/message in place,
        keeping the current selections."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        self.heading_label.setText(self._t("nav.locations"))
        self.all_label.setText(self._t("locations.all_by_division"))
        self.saved_label.setText(self._t("locations.saved_title"))
        self.save_button.setText(self._t("locations.save_button"))
        self.remove_button.setText(self._t("locations.remove_button"))
        # refresh() preserves selections without emitting; a language
        # change must never change the dashboard location.
        self.refresh()
        if self._message is not None:
            self._render_message()

    def _render_message(self) -> None:
        key, values, is_error = self._message
        text = (self._t(key, **values) if key else
                self._translator.error_text(str(values), self._language))
        self._show(text, is_error=is_error, remember=False)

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

    @staticmethod
    def _selected_id(list_widget: QListWidget) -> int | None:
        item = list_widget.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def reset_transient(self) -> None:
        self._message = None
        self.message_label.setText('')
        self.message_label.hide()

    def refresh(self) -> None:
        selected = (self._selected_id(self.location_list),
                    self._selected_id(self.saved_list))
        for widget in (self.location_list, self.saved_list):
            widget.blockSignals(True)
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
            self.saved_list.addItem(self._t("locations.login_to_save"))
            self.remove_button.setEnabled(False)
            self._restore_selection(selected)
            return
        saved = self._locations.saved_for(user)
        if not saved:
            self.saved_list.addItem(self._t("locations.none_saved"))
        for location in saved:
            item = QListWidgetItem(f"{location.name} ({location.division})")
            item.setData(Qt.ItemDataRole.UserRole, location.location_id)
            self.saved_list.addItem(item)
        self.remove_button.setEnabled(bool(saved))
        self._restore_selection(selected)

    def _restore_selection(self, selected) -> None:
        for widget, location_id in zip(
                (self.location_list, self.saved_list), selected):
            if location_id is not None:
                for row in range(widget.count()):
                    if widget.item(row).data(
                            Qt.ItemDataRole.UserRole) == location_id:
                        widget.setCurrentRow(row)
                        break
            widget.blockSignals(False)

    def _prompt_login(self) -> None:
        self._show_key("locations.login_prompt", is_error=True)
        if self._on_login_required is not None:
            self._on_login_required()

    def _do_save(self) -> None:
        if self._auth.current_user is None:
            self._prompt_login()
            return
        location_id = self._selected_id(self.location_list)
        if location_id is None:
            self._show_key("locations.select_first", is_error=True)
            return
        try:
            location = self._locations.save(self._auth.current_user, location_id)
        except LocationError as error:
            self._show(str(error), is_error=True)
            return
        self.refresh()
        self._show_key("locations.saved_message", name=location.name)

    def _do_remove(self) -> None:
        if self._auth.current_user is None:
            self._prompt_login()
            return
        location_id = self._selected_id(self.saved_list)
        if location_id is None:
            self._show_key("locations.select_saved_first", is_error=True)
            return
        try:
            location = self._locations.unsave(self._auth.current_user, location_id)
        except LocationError as error:
            self._show(str(error), is_error=True)
            return
        self.refresh()
        self._show_key("locations.removed_message", name=location.name)
