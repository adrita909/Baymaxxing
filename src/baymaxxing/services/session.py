"""S2-03 / FR-01: guest access and feature gating.

The app always starts as a guest, so public AQI features work from launch
with no account. Private features (profile, diary, summaries, saved
locations, account deletion) need a registered user.

Pure Python, no Qt, so it is easy to unit test (S4-03).
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional


class Role(Enum):
    USER = "user"
    ADMIN = "admin"


class Feature(Enum):
    # Public: guests can use these (FR-01, US-01 to US-05, US-11, US-12)
    DASHBOARD = "dashboard"
    LOCATIONS = "locations"
    FORECAST = "forecast"
    ADVICE = "advice"
    PLANNER = "planner"
    HISTORY = "history"
    LANGUAGE = "language"
    # Private: registered users only
    PROFILE = "profile"
    DIARY = "diary"
    SUMMARY = "summary"
    SAVED_LOCATIONS = "saved_locations"
    DELETE_ACCOUNT = "delete_account"
    # Admin only (OPT-01): registered is not enough, role must be admin
    ADMIN_PANEL = "admin_panel"


PUBLIC_FEATURES = frozenset({
    Feature.DASHBOARD, Feature.LOCATIONS, Feature.FORECAST, Feature.ADVICE,
    Feature.PLANNER, Feature.HISTORY, Feature.LANGUAGE,
})
PRIVATE_FEATURES = frozenset(Feature) - PUBLIC_FEATURES


@dataclass(frozen=True)
class CurrentUser:
    user_id: int
    name: str
    role: Role = Role.USER


class AccessDenied(PermissionError):
    """Raised when a guest tries to use a registered-only feature."""


class Session:
    """Holds who is using the app right now. No user means guest."""

    def __init__(self) -> None:
        self._user: Optional[CurrentUser] = None
        self._listeners: list[Callable[["Session"], None]] = []

    @property
    def user(self) -> Optional[CurrentUser]:
        return self._user

    @property
    def is_guest(self) -> bool:
        return self._user is None

    @property
    def is_registered(self) -> bool:
        return self._user is not None

    @property
    def display_name(self) -> str:
        return "Guest" if self._user is None else self._user.name

    def subscribe(self, callback: Callable[["Session"], None]) -> None:
        """Call callback whenever login state changes (e.g. refresh the sidebar)."""
        self._listeners.append(callback)

    def login(self, user: CurrentUser) -> None:
        self._user = user
        self._notify()

    def logout(self) -> None:
        self._user = None
        self._notify()

    def continue_as_guest(self) -> None:
        """The 'Continue as Guest' button. Same state as logged out."""
        self.logout()

    def can_access(self, feature: Feature) -> bool:
        if feature is Feature.ADMIN_PANEL:
            return self._user is not None and self._user.role is Role.ADMIN
        return feature in PUBLIC_FEATURES or self.is_registered

    def require(self, feature: Feature) -> None:
        if not self.can_access(feature):
            raise AccessDenied(f"Login required for: {feature.value}")

    def _notify(self) -> None:
        for callback in list(self._listeners):
            callback(self)
