"""S3-05 general guidance and S3-06 profile-adjusted advice screen.

Works for guests (General profile). Logged-in users start from their
saved health profile (S2-07); anyone can pick a different profile or
switch the advice between English and Bangla. The global S3-10
language switch also sets this screen's language via set_language(). When the
dashboard has already loaded a current AQI it is used as the starting
value; the value stays editable and no fetch is triggered here.
"""
from __future__ import annotations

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
        form.setVerticalSpacing(14)
        form.setHorizontalSpacing(18)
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
        self.advice_label.setObjectName("adviceText")
        self.advice_label.setWordWrap(True)
        layout.addWidget(self.advice_label)
        # S3-05: general guidance for everyone, below profile advice.
        self.general_title_label = QLabel("General guidance")
        self.general_title_label.setObjectName("screenTitle")
        layout.addWidget(self.general_title_label)
        self.general_label = QLabel("")
        self.general_label.setObjectName("generalText")
        self.general_label.setWordWrap(True)
        layout.addWidget(self.general_label)
        layout.addStretch(1)
        self.refresh()

    def set_language(self, language: str) -> None:
        """S3-10: follow the app-wide Bangla/English choice."""
        lang = normalize_language(language)
        index = self.language_combo.findData(lang)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)
        self.heading_label.setText(self._translator.text("advisory.title", lang))
        self.general_title_label.setText(
            self._translator.text("advisory.general_title", lang))
        self._do_advise()

    def refresh(self) -> None:
        current_aqi = self._aqi_provider() if self._aqi_provider else None
        if current_aqi is not None:
            self.aqi_spin.setValue(current_aqi)
            self.source_label.setText(
                "AQI value taken from the dashboard's current reading; "
                "edit it to check advice for another value.")
        else:
            self.source_label.setText(
                "Enter an AQI value, or open the Dashboard first to use "
                "its current reading.")
        profile_type = self._profiles.profile_type_for(self._auth.current_user)
        index = self.profile_combo.findData(profile_type)
        if index >= 0:
            self.profile_combo.setCurrentIndex(index)
        self._do_advise()

    def _do_advise(self) -> None:
        try:
            text = self._advisory.advise(
                self.aqi_spin.value(),
                self.profile_combo.currentData(),
                self.language_combo.currentData(),
            )
        except AdvisoryError as error:
            text = str(error)
        self.advice_label.setText(text)
        # S3-05 general guidance follows the same language choice.
        language = self.language_combo.currentData()
        try:
            general = general_advisory(self.aqi_spin.value(), language)
            lines = [f"AQI {general.aqi} - {general.category}",
                     general.advice]
            lines.extend(f"- {tip}" for tip in general.tips)
            lines.append(general.disclaimer)
            self.general_label.setText("\n".join(lines))
        except AdvisoryError as error:
            self.general_label.setText(str(error))
