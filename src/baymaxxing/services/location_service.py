from __future__ import annotations

from ..data.repository import DatabaseRepository
from ..domain.models import Location, User


class LocationService:

    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    def by_division(self) -> dict[str, list[Location]]:
        raise NotImplementedError

    def save(self, user: User, location: Location) -> None:
        raise NotImplementedError

    def saved_for(self, user: User) -> list[Location]:
        raise NotImplementedError
