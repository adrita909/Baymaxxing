"""S3-05 general guidance and S3-06 profile-adjusted advice screen.

Works for guests (General profile). Logged-in users start from their
saved health profile (S2-07); anyone can pick a different profile or
switch the advice between English and Bangla. The global S3-10
language switch also sets this screen's language via set_language(). When the
dashboard has already loaded a current AQI it is used as the starting
value; the value stays editable and no fetch is triggered here.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from typing import Callable

from ..domain.models import ProfileType
from ..services.advisory_service import (
    AdvisoryError,
    HealthAdvisoryService,
    general_advisory,
)
from ..services.auth_service import AuthService
from ..services.profile_service import PROFILE_LABELS, ProfileService
from ..services.translator import Translator, normalize_language


class AdvisoryScreen(QWidget):
    # Emitted when the user picks a language here, so MainWindow can
    # apply it app-wide (previously this combo only changed this
    # screen and desynced from the rest of the app).
    language_changed = Signal(str)

    def __init__(
        self,
        advisory_service: HealthAdvisoryService,
        auth_service: AuthService,
        profile_service: ProfileService,
        aqi_provider: Callable[[], int | None] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self._advisory = advisory_service
        self._auth = auth_service
        self._profiles = profile_service
        self._aqi_provider = aqi_provider
        self._language = "en"
        self._source_from_dashboard: bool | None = None
        self._manual = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(12)
        self._translator = Translator()
        self.heading_label = QLabel("Health Advisory")
        self.heading_label.setObjectName("screenTitle")
        layout.addWidget(self.heading_label)

        card = QFrame()
        card.setObjectName("card")
        form = QFormLayout(card)
        self._form = form
        self.aqi_spin = QSpinBox()
        self.aqi_spin.setRange(0, 500)
        self.aqi_spin.setValue(120)
        self.profile_combo = QComboBox()
        for profile_type in ProfileType:
            self.profile_combo.addItem(PROFILE_LABELS[profile_type], profile_type)
        self.language_combo = QComboBox()
        self.language_combo.addItem("English", "en")
        self.language_combo.addItem("বাংলা (Bangla)", "bn")
        self.advise_button = QPushButton("Get advice")
        self.advise_button.clicked.connect(self._do_advise)
        for control in (self.aqi_spin, self.profile_combo,
                        self.language_combo, self.advise_button):
            control.setMinimumHeight(42)
        form.addRow("AQI value", self.aqi_spin)
        form.addRow("Health profile", self.profile_combo)
        form.addRow("Language / ভাষা", self.language_combo)
        form.addRow("", self.advise_button)
        layout.addWidget(card)
        self.source_label = QLabel("")
        self.source_label.setWordWrap(True)
        layout.addWidget(self.source_label)

        self.advice_label = QLabel("")
        self.advice_label.setObjectName("card")
        self.advice_label.setWordWrap(True)
        layout.addWidget(self.advice_label)
        # S3-05: general guidance for everyone, below profile advice.
        self.general_title_label = QLabel("General guidance")
        self.general_title_label.setObjectName("screenTitle")
        layout.addWidget(self.general_title_label)
        self.general_label = QLabel("")
        self.general_label.setObjectName("card")
        self.general_label.setWordWrap(True)
        layout.addWidget(self.general_label)
        layout.addStretch(1)
        self.language_combo.currentIndexChanged.connect(
            self._on_language_combo_changed)
        self.aqi_spin.valueChanged.connect(
            lambda _v: setattr(self, "_manual", True))
        self.profile_combo.activated.connect(
            lambda _i: setattr(self, "_manual", True))
        self.refresh()
        self._manual = False

    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def _on_language_combo_changed(self, _index: int) -> None:
        language = self.language_combo.currentData()
        if language and normalize_language(language) != self._language:
            self.set_language(language)
            self.language_changed.emit(self._language)

    def set_language(self, language: str, translator=None) -> None:
        """S3-10: follow the app-wide Bangla/English choice."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        lang = self._language
        index = self.language_combo.findData(lang)
        if index >= 0:
            self.language_combo.blockSignals(True)
            self.language_combo.setCurrentIndex(index)
            self.language_combo.blockSignals(False)
        self.heading_label.setText(self._t("advisory.title"))
        self.general_title_label.setText(self._t("advisory.general_title"))
        for field, key in ((self.aqi_spin, "advisory.aqi_label"),
                           (self.profile_combo, "advisory.profile"),
                           (self.language_combo, "settings.language")):
            label = self._form.labelForField(field)
            if label is not None:
                label.setText(self._t(key))
        for index in range(self.profile_combo.count()):
            profile_type = self.profile_combo.itemData(index)
            self.profile_combo.setItemText(
                index, self._t(f"profile_type.{profile_type.value}"))
        self.advise_button.setText(self._t("advisory.get_advice"))
        self._render_source()
        self._do_advise()

    def _render_source(self) -> None:
        if self._source_from_dashboard is None:
            return
        self.source_label.setText(self._t(
            "advisory.source_dashboard" if self._source_from_dashboard
            else "advisory.source_enter"))

    def reset_transient(self) -> None:
        self.aqi_spin.setValue(120)
        self._manual = False
        self._source_from_dashboard = None
        self.source_label.setText("")

    def refresh(self) -> None:
        current_aqi = self._aqi_provider() if self._aqi_provider else None
        if not self._manual:
            self._source_from_dashboard = current_aqi is not None
            if current_aqi is not None:
                self.aqi_spin.setValue(current_aqi)
            profile_type = self._profiles.profile_type_for(
                self._auth.current_user)
            index = self.profile_combo.findData(profile_type)
            if index >= 0:
                self.profile_combo.setCurrentIndex(index)
            self._manual = False  # programmatic sync is not manual
        self._render_source()
        self._do_advise()

    def _do_advise(self) -> None:
        try:
            text = self._advisory.advise(
                self.aqi_spin.value(),
                self.profile_combo.currentData(),
                self.language_combo.currentData(),
            )
        except AdvisoryError as error:
            text = self._translator.error_text(
                str(error), self.language_combo.currentData())
        self.advice_label.setText(text)
        # S3-05 general guidance follows the same language choice.
        language = self.language_combo.currentData()
        try:
            general = self._advisory.general_guidance(
                self.aqi_spin.value(), language)
            lines = [f"AQI {general.aqi} - {general.category}",
                     general.advice]
            lines.extend(f"- {tip}" for tip in general.tips)
            lines.append(general.disclaimer)
            self.general_label.setText("\n".join(lines))
        except AdvisoryError as error:
            self.general_label.setText(
                self._translator.error_text(str(error), language))
