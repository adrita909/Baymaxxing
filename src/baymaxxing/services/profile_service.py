"""S2-07: health profile management (7 profiles).

The profile is voluntary and deletable (FR-11, NFR-06): a user may have
no profile at all, change it at any time, or delete it. Login is
enforced here in the service, not only in the GUI.
"""
from __future__ import annotations

from ..data.repository import DatabaseRepository
from ..domain.models import HealthProfile, ProfileType, User

PROFILE_LABELS: dict[ProfileType, str] = {
    ProfileType.GENERAL: "General",
    ProfileType.CHILD: "Child",
    ProfileType.ELDERLY: "Elderly",
    ProfileType.PREGNANT: "Pregnant",
    ProfileType.RESPIRATORY: "Asthma / respiratory",
    ProfileType.HEART: "Heart condition",
    ProfileType.OUTDOOR_WORKER: "Outdoor worker",
}


class ProfileError(ValueError):
    """User-facing profile failure."""


def require_user(user: User | None) -> User:
    if user is None or user.user_id is None:
        raise ProfileError("Please log in to use your health profile.")
    return user


def coerce_profile_type(value: ProfileType | str) -> ProfileType:
    if isinstance(value, ProfileType):
        return value
    try:
        return ProfileType(str(value).strip().lower())
    except ValueError:
        raise ProfileError("Please choose one of the seven health profiles.") from None


class ProfileService:
    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    def get_profile(self, user: User) -> HealthProfile | None:
        """The saved profile, or None if the user has not chosen one."""
        require_user(user)
        return self._repository.get_profile(user.user_id)

    def profile_type_for(self, user: User | None) -> ProfileType:
        """Saved profile type, defaulting to General (also for guests)."""
        if user is None:
            return ProfileType.GENERAL
        profile = self.get_profile(user)
        return profile.profile_type if profile else ProfileType.GENERAL

    def set_profile(
        self, user: User, profile_type: ProfileType | str
    ) -> HealthProfile:
        require_user(user)
        profile_type = coerce_profile_type(profile_type)
        try:
            self._repository.set_profile(user.user_id, profile_type)
        except Exception:
            raise ProfileError(
                "Please log in to use your health profile.") from None
        return HealthProfile(user.user_id, profile_type)

    def delete_profile(self, user: User) -> bool:
        """Remove the profile; True if one existed."""
        require_user(user)
        return self._repository.delete_profile(user.user_id)
