"""OPT-01 (optional): admin panel backend — advice rules + thresholds.

The card is optional and says to confirm with the teacher; it was built
because time allowed. It edits the ``advice_rules`` and ``thresholds``
tables that already existed in the schema, and the edits genuinely
change HealthAdvisoryService output (advice text and warning level).

Who is an admin? Either of:
- the user's ``role`` column is ``'admin'`` (grant it in SQLite, see
  README), or
- the user's email is listed in the ``BAYMAXXING_ADMIN_EMAILS``
  environment variable (comma-separated) — such an account is also
  stored with role ``'admin'`` when it registers.

Every read/write here re-checks the role in the service layer, so
hiding the screen in the GUI is only cosmetics. Password hashes are
never read or shown by this service.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Iterable

from ..data.repository import DatabaseRepository
from ..domain.models import ProfileType, User
from .advisory_service import (
    ADVICE_CATEGORIES,
    DEFAULT_THRESHOLDS,
    default_advice_rule,
)
from .profile_service import ProfileError, coerce_profile_type

ADMIN_EMAILS_ENV = "BAYMAXXING_ADMIN_EMAILS"
MAX_MESSAGE_LENGTH = 500


class AdminError(PermissionError):
    """User-facing admin failure (not an admin, or invalid edit)."""


def admin_emails_from_env(env: dict | None = None) -> frozenset[str]:
    raw = (env if env is not None else os.environ).get(ADMIN_EMAILS_ENV, "")
    return frozenset(part.strip().lower()
                     for part in raw.split(",") if part.strip())


@dataclass(frozen=True)
class AdviceRule:
    aqi_category: str
    profile_type: ProfileType
    message_en: str
    message_bn: str


class AdminService:
    def __init__(self, repository: DatabaseRepository,
                 admin_emails: Iterable[str] | None = None) -> None:
        self._repository = repository
        self._admin_emails = (admin_emails_from_env()
                              if admin_emails is None else frozenset(
                                  e.strip().lower() for e in admin_emails))

    # -- role check ---------------------------------------------------------
    def is_admin(self, user: User | None) -> bool:
        if user is None:
            return False
        return (getattr(user, "role", "user") == "admin"
                or user.email.strip().lower() in self._admin_emails)

    def require_admin(self, user: User | None) -> None:
        if user is None:
            raise AdminError("Please log in as an admin to use the admin panel.")
        if not self.is_admin(user):
            raise AdminError("Only admin accounts can use the admin panel.")

    # -- thresholds -----------------------------------------------------------
    def thresholds(self, user: User | None) -> dict[ProfileType, int]:
        self.require_admin(user)
        result = {}
        for profile_type, default in DEFAULT_THRESHOLDS.items():
            stored = self._repository.get_threshold(profile_type)
            result[profile_type] = default if stored is None else stored
        return result

    def set_threshold(self, user: User | None,
                      profile_type: ProfileType | str, warning_aqi: int) -> None:
        self.require_admin(user)
        try:
            profile_type = coerce_profile_type(profile_type)
        except ProfileError:
            raise AdminError("Unknown health profile.") from None
        if (isinstance(warning_aqi, bool)
                or not isinstance(warning_aqi, int)
                or not 0 <= warning_aqi <= 500):
            raise AdminError(
                "Warning threshold must be a whole number between 0 and 500.")
        self._repository.set_threshold(profile_type, warning_aqi)

    # -- advice rules ---------------------------------------------------------
    def advice_rules(self, user: User | None) -> list[AdviceRule]:
        self.require_admin(user)
        rules = []
        for category in ADVICE_CATEGORIES:
            for profile_type in ProfileType:
                stored = self._repository.get_advice_rule(category, profile_type)
                en, bn = stored if stored is not None else default_advice_rule(
                    category, profile_type)
                rules.append(AdviceRule(category, profile_type, en, bn))
        return rules

    def set_advice_rule(self, user: User | None, aqi_category: str,
                        profile_type: ProfileType | str,
                        message_en: str, message_bn: str) -> None:
        self.require_admin(user)
        if aqi_category not in ADVICE_CATEGORIES:
            raise AdminError(f"Unknown AQI category: {aqi_category}")
        try:
            profile_type = coerce_profile_type(profile_type)
        except ProfileError:
            raise AdminError("Unknown health profile.") from None
        if not isinstance(message_en, str) or not isinstance(message_bn, str):
            raise AdminError(
                "Advice text must not be empty in English or Bangla.")
        message_en = message_en.strip()
        message_bn = message_bn.strip()
        if not message_en or not message_bn:
            raise AdminError(
                "Advice text must not be empty in English or Bangla.")
        if (len(message_en) > MAX_MESSAGE_LENGTH
                or len(message_bn) > MAX_MESSAGE_LENGTH):
            raise AdminError(
                f"Advice text must be {MAX_MESSAGE_LENGTH} characters or fewer.")
        self._repository.set_advice_rule(
            aqi_category, profile_type, message_en, message_bn)

    # -- reset ------------------------------------------------------------------
    def reset_defaults(self, user: User | None) -> None:
        """Restore every threshold and advice rule to the shipped defaults."""
        self.require_admin(user)
        for profile_type, warning_aqi in DEFAULT_THRESHOLDS.items():
            self._repository.set_threshold(profile_type, warning_aqi)
        self._repository.clear_advice_rules()
        for category in ADVICE_CATEGORIES:
            for profile_type in ProfileType:
                en, bn = default_advice_rule(category, profile_type)
                self._repository.seed_advice_rule(
                    category, profile_type, en, bn)
