from __future__ import annotations

from ..data.repository import DatabaseRepository
from ..domain.models import HealthProfile, ProfileType, User


class ProfileService:

    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    def get_profile(self, user: User) -> HealthProfile:
        raise NotImplementedError

    def set_profile(self, user: User, profile_type: ProfileType) -> None:
        raise NotImplementedError
