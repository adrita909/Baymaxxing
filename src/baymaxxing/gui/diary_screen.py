"""S3-08: Exposure Diary screen (add, edit, view, delete records)."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..domain.models import Activity, ExposureRecord
from ..services.auth_service import AuthService
from ..services.diary_service import DiaryError, ExposureDiaryService
from ..services.location_service import LocationService


class DiaryScreen(QWidget):
    def __init__(
        self,
        diary_service: ExposureDiaryService,
        location_service: LocationService,
        auth_service: AuthService,
        parent=None,
    ):
        super().__init__(parent)
        self._diary = diary_service
        self._locations = location_service
        self._auth = auth_service
        self._editing_id: int | None = None
        self._records: dict[int, ExposureRecord] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self.heading_label = QLabel("Exposure Diary")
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
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setMaximumDate(QDate.currentDate())
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(1, 1440)
        self.duration_spin.setValue(60)
        self.duration_spin.setSuffix(" minutes")
        self.activity_combo = QComboBox()
        for activity in Activity:
            self.activity_combo.addItem(activity.value.capitalize(), activity)
        self.location_combo = QComboBox()
        self.aqi_spin = QSpinBox()
        self.aqi_spin.setRange(-1, 500)
        self.aqi_spin.setValue(-1)
        self.aqi_spin.setSpecialValueText("Use latest stored reading")
        form.addRow("Date", self.date_edit)
        form.addRow("Duration", self.duration_spin)
        form.addRow("Activity", self.activity_combo)
        form.addRow("Location", self.location_combo)
        form.addRow("AQI reference (optional)", self.aqi_spin)
        buttons = QHBoxLayout()
        self.save_button = QPushButton("Add record")
        self.save_button.clicked.connect(self._do_save)
        self.cancel_button = QPushButton("Cancel edit")
        self.cancel_button.clicked.connect(self._reset_form)
        self.cancel_button.hide()
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.cancel_button)
        form.addRow("", buttons)
        layout.addWidget(card)

        layout.addWidget(QLabel("<b>Your records</b>"))
        self.record_list = QListWidget()
        layout.addWidget(self.record_list, 1)
        row = QHBoxLayout()
        self.edit_button = QPushButton("Edit selected")
        self.edit_button.clicked.connect(self._do_edit)
        self.delete_button = QPushButton("Delete selected")
        self.delete_button.clicked.connect(self._do_delete)
        row.addWidget(self.edit_button)
        row.addWidget(self.delete_button)
        layout.addLayout(row)

    def _show(self, text: str, is_error: bool = False) -> None:
        self.message_label.setText(text)
        self.message_label.setProperty("error", is_error)
        self.message_label.style().unpolish(self.message_label)
        self.message_label.style().polish(self.message_label)
        self.message_label.show()


    def set_language(self, language: str, translator=None) -> None:
        """S4-06 usability fix: heading follows Bangla/English choice."""
        if translator is not None:
            self.heading_label.setText(translator.text("nav.diary", language))

    def refresh(self) -> None:
        self.date_edit.setMaximumDate(QDate.currentDate())
        chosen_location = self.location_combo.currentData()
        self.location_combo.clear()
        location_names = {}
        for location in self._locations.all_locations():
            location_names[location.location_id] = location.name
            self.location_combo.addItem(
                f"{location.name} ({location.division})", location.location_id
            )
        user = self._auth.current_user
        # Keep the user's chosen location; only default (to a saved
        # location, S2-09) when nothing has been chosen yet.
        index = self.location_combo.findData(chosen_location)
        if index < 0 and user is not None:
            saved = self._locations.saved_for(user)
            if saved:
                index = self.location_combo.findData(saved[0].location_id)
        if index >= 0:
            self.location_combo.setCurrentIndex(index)
        self.record_list.clear()
        self._records = {}
        if user is None:
            self.record_list.addItem("Log in to use your exposure diary.")
            return
        records = self._diary.list(user)
        if not records:
            self.record_list.addItem("No diary records yet.")
        for record in records:
            self._records[record.record_id] = record
            aqi = record.aqi_ref if record.aqi_ref is not None else "-"
            item = QListWidgetItem(
                f"{record.date.isoformat()} | {record.duration_minutes} min | "
                f"{record.activity.value} | "
                f"{location_names.get(record.location_id, 'Unknown')} | AQI {aqi}"
            )
            item.setData(Qt.ItemDataRole.UserRole, record.record_id)
            self.record_list.addItem(item)

    def _reset_form(self) -> None:
        self._editing_id = None
        self.save_button.setText("Add record")
        self.cancel_button.hide()
        self.date_edit.setDate(QDate.currentDate())
        self.duration_spin.setValue(60)
        self.aqi_spin.setValue(-1)

    def _form_record(self) -> ExposureRecord:
        qdate = self.date_edit.date()
        return ExposureRecord(
            record_id=self._editing_id,
            user_id=self._auth.current_user.user_id,
            date=date(qdate.year(), qdate.month(), qdate.day()),
            duration_minutes=self.duration_spin.value(),
            activity=self.activity_combo.currentData(),
            location_id=self.location_combo.currentData(),
            aqi_ref=None if self.aqi_spin.value() < 0 else self.aqi_spin.value(),
        )

    def _do_save(self) -> None:
        if self._auth.current_user is None:
            self._show("Please log in to use your exposure diary.", is_error=True)
            return
        if self.location_combo.currentData() is None:
            self._show("No locations are available yet.", is_error=True)
            return
        try:
            if self._editing_id is None:
                self._diary.add(self._auth.current_user, self._form_record())
                message = "Diary record added."
            else:
                self._diary.update(self._auth.current_user, self._form_record())
                message = "Diary record updated."
        except DiaryError as error:
            self._show(str(error), is_error=True)
            return
        self._reset_form()
        self.refresh()
        self._show(message)

    def _selected_record(self) -> ExposureRecord | None:
        item = self.record_list.currentItem()
        if item is None:
            return None
        return self._records.get(item.data(Qt.ItemDataRole.UserRole))

    def _do_edit(self) -> None:
        record = self._selected_record()
        if record is None:
            self._show("Select a record to edit.", is_error=True)
            return
        self._editing_id = record.record_id
        self.date_edit.setDate(
            QDate(record.date.year, record.date.month, record.date.day)
        )
        self.duration_spin.setValue(record.duration_minutes)
        self.activity_combo.setCurrentIndex(
            self.activity_combo.findData(record.activity)
        )
        self.location_combo.setCurrentIndex(
            self.location_combo.findData(record.location_id)
        )
        self.aqi_spin.setValue(-1 if record.aqi_ref is None else record.aqi_ref)
        self.save_button.setText("Save changes")
        self.cancel_button.show()
        self._show("Editing the selected record.")

    def _do_delete(self) -> None:
        record = self._selected_record()
        if record is None:
            self._show("Select a record to delete.", is_error=True)
            return
        try:
            self._diary.delete(self._auth.current_user, record.record_id)
        except DiaryError as error:
            self._show(str(error), is_error=True)
            return
        if self._editing_id == record.record_id:
            self._reset_form()
        self.refresh()
        self._show("Diary record deleted.")
