"""OPT-01 (optional): admin panel screen.

Edits the advice_rules and thresholds tables through AdminService,
which re-checks the admin role on every call — this screen only hides
the controls from guests/non-admins, it is not the security boundary.
No user data (and never password hashes) is shown here.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..domain.models import ProfileType
from ..services.admin_service import AdminError, AdminService
from ..services.advisory_service import ADVICE_CATEGORIES
from ..services.auth_service import AuthService
from ..services.profile_service import PROFILE_LABELS
from ..services.translator import Translator, normalize_language

_HEADINGS = {"en": "Admin Panel", "bn": "অ্যাডমিন প্যানেল"}


class AdminScreen(QWidget):
    def __init__(self, admin_service: AdminService,
                 auth_service: AuthService, parent=None):
        super().__init__(parent)
        self._admin = admin_service
        self._auth = auth_service
        self._language = "en"
        self._translator = Translator()
        # (key, values) for the status line; ("", raw) for service errors
        self._status: tuple[str, object] = ("", "")
        self._dirty = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 28, 32, 28)
        outer.setSpacing(12)
        self.heading_label = QLabel(_HEADINGS["en"])
        self.heading_label.setObjectName("screenTitle")
        outer.addWidget(self.heading_label)
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        outer.addWidget(self.status_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setSpacing(16)

        # -- warning thresholds, one spin box per profile -------------------
        threshold_card = QFrame()
        threshold_card.setObjectName("card")
        threshold_layout = QVBoxLayout(threshold_card)
        self.thresholds_title_label = QLabel(
            "<b>Warning thresholds</b> — AQI at/above which each profile "
            "is warned (0–500).")
        self.thresholds_title_label.setWordWrap(True)
        threshold_layout.addWidget(self.thresholds_title_label)
        form = QFormLayout()
        self._threshold_form = form
        self.threshold_spins: dict[ProfileType, QSpinBox] = {}
        for profile_type in ProfileType:
            spin = QSpinBox()
            spin.setRange(0, 500)
            self.threshold_spins[profile_type] = spin
            form.addRow(PROFILE_LABELS[profile_type], spin)
        threshold_layout.addLayout(form)
        self.save_thresholds_button = QPushButton("Save thresholds")
        self.save_thresholds_button.clicked.connect(self._save_thresholds)
        threshold_layout.addWidget(self.save_thresholds_button)
        layout.addWidget(threshold_card)

        # -- advice rule editor ----------------------------------------------
        rule_card = QFrame()
        rule_card.setObjectName("card")
        rule_layout = QVBoxLayout(rule_card)
        self.rules_title_label = QLabel(
            "<b>Advice rules</b> — text shown for an AQI category and "
            "profile. The per-profile note is still added after it.")
        self.rules_title_label.setWordWrap(True)
        rule_layout.addWidget(self.rules_title_label)
        rule_form = QFormLayout()
        self._rule_form = rule_form
        self.category_combo = QComboBox()
        for category in ADVICE_CATEGORIES:
            # Display text is translated; data keeps the English
            # category name the service/DB use as the key.
            self.category_combo.addItem(category, category)
        self.profile_combo = QComboBox()
        for profile_type in ProfileType:
            self.profile_combo.addItem(
                PROFILE_LABELS[profile_type], profile_type)
        self.message_en_edit = QTextEdit()
        self.message_en_edit.setFixedHeight(70)
        self.message_bn_edit = QTextEdit()
        self.message_bn_edit.setFixedHeight(70)
        rule_form.addRow("AQI category", self.category_combo)
        rule_form.addRow("Profile", self.profile_combo)
        rule_form.addRow("Advice (English)", self.message_en_edit)
        rule_form.addRow("Advice (Bangla)", self.message_bn_edit)
        rule_layout.addLayout(rule_form)
        self.save_rule_button = QPushButton("Save advice rule")
        self.save_rule_button.clicked.connect(self._save_rule)
        rule_layout.addWidget(self.save_rule_button)
        layout.addWidget(rule_card)

        self.reset_button = QPushButton("Reset thresholds and advice to defaults")
        self.reset_button.clicked.connect(self._reset_defaults)
        layout.addWidget(self.reset_button)
        layout.addStretch(1)

        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        self.category_combo.currentIndexChanged.connect(self._load_rule)
        self.profile_combo.currentIndexChanged.connect(self._load_rule)
        for spin in self.threshold_spins.values():
            spin.valueChanged.connect(
                lambda _v: setattr(self, "_dirty", True))
        self.message_en_edit.textChanged.connect(
            lambda: setattr(self, "_dirty", True))
        self.message_bn_edit.textChanged.connect(
            lambda: setattr(self, "_dirty", True))
        self.refresh()
        self._dirty = False

    # -- helpers ---------------------------------------------------------------
    def _user(self):
        return self._auth.current_user

    def _set_controls_enabled(self, enabled: bool) -> None:
        for widget in (*self.threshold_spins.values(),
                       self.save_thresholds_button, self.category_combo,
                       self.profile_combo, self.message_en_edit,
                       self.message_bn_edit, self.save_rule_button,
                       self.reset_button):
            widget.setEnabled(enabled)

    def _t(self, key: str, **values) -> str:
        return self._translator.text(key, self._language, **values)

    def _set_status(self, key: str = "", raw: str = "", **values) -> None:
        self._status = (key, values if key else raw)
        self._render_status()

    def _render_status(self) -> None:
        key, values = self._status
        self.status_label.setText(
            self._t(key, **values) if key else
            self._translator.error_text(str(values), self._language))

    def set_language(self, language: str, translator=None) -> None:
        """S3-10: translate every label/button/combo and the status
        line without reloading (unsaved edits are kept)."""
        if translator is not None:
            self._translator = translator
        self._language = normalize_language(language)
        self.heading_label.setText(self._t("nav.admin"))
        self.thresholds_title_label.setText(self._t("admin.thresholds_title"))
        self.rules_title_label.setText(self._t("admin.rules_title"))
        for profile_type, spin in self.threshold_spins.items():
            label = self._threshold_form.labelForField(spin)
            if label is not None:
                label.setText(self._t(f"profile_type.{profile_type.value}"))
        for field, key in ((self.category_combo, "admin.category"),
                           (self.profile_combo, "admin.profile"),
                           (self.message_en_edit, "admin.advice_en"),
                           (self.message_bn_edit, "admin.advice_bn")):
            label = self._rule_form.labelForField(field)
            if label is not None:
                label.setText(self._t(key))
        for index in range(self.category_combo.count()):
            self.category_combo.setItemText(
                index, self._translator.category_text(
                    self.category_combo.itemData(index), self._language))
        for index in range(self.profile_combo.count()):
            profile_type = self.profile_combo.itemData(index)
            self.profile_combo.setItemText(
                index, self._t(f"profile_type.{profile_type.value}"))
        self.save_thresholds_button.setText(self._t("admin.save_thresholds"))
        self.save_rule_button.setText(self._t("admin.save_rule"))
        self.reset_button.setText(self._t("admin.reset"))
        self._render_status()

    def reset_transient(self) -> None:
        self._dirty = False
        self._status = ("", "")
        self.message_en_edit.clear()
        self.message_bn_edit.clear()

    def refresh(self) -> None:
        user = self._user()
        if not self._admin.is_admin(user):
            self._set_controls_enabled(False)
            self._set_status("admin.only")
            return
        self._set_controls_enabled(True)
        self._set_status("admin.logged_in", email=user.email)
        try:
            thresholds = self._admin.thresholds(user)
        except AdminError as error:
            self._set_status(raw=str(error))
            return
        if not self._dirty:
            for profile_type, spin in self.threshold_spins.items():
                spin.setValue(thresholds[profile_type])
            self._load_rule()

    def _load_rule(self) -> None:
        if not self._admin.is_admin(self._user()):
            return
        category = self.category_combo.currentData()
        profile_type = self.profile_combo.currentData()
        for rule in self._admin.advice_rules(self._user()):
            if (rule.aqi_category == category
                    and rule.profile_type is profile_type):
                self.message_en_edit.setPlainText(rule.message_en)
                self.message_bn_edit.setPlainText(rule.message_bn)
                self._dirty = False
                return

    # -- actions (service re-checks the role every time) -----------------------
    def _save_thresholds(self) -> None:
        try:
            for profile_type, spin in self.threshold_spins.items():
                self._admin.set_threshold(
                    self._user(), profile_type, spin.value())
        except AdminError as error:
            self._set_status(raw=str(error))
            return
        self._dirty = False
        self._set_status("admin.thresholds_saved")

    def _save_rule(self) -> None:
        try:
            self._admin.set_advice_rule(
                self._user(), self.category_combo.currentData(),
                self.profile_combo.currentData(),
                self.message_en_edit.toPlainText(),
                self.message_bn_edit.toPlainText())
        except AdminError as error:
            self._set_status(raw=str(error))
            return
        self._dirty = False
        self._set_status("admin.rule_saved")

    def _reset_defaults(self) -> None:
        try:
            self._admin.reset_defaults(self._user())
        except AdminError as error:
            self._set_status(raw=str(error))
            return
        self._dirty = False
        self.refresh()
        self._set_status("admin.reset_done")
