from __future__ import annotations

from ..data.repository import DatabaseRepository
from ..domain.models import AQIRecord, Location
from ..providers.base import AQIProvider


class AQIService:

    def __init__(self, provider: AQIProvider, repository: DatabaseRepository) -> None:
        self._provider = provider
        self._repository = repository

    def current(self, location: Location) -> AQIRecord | None:
        raise NotImplementedError

    def history(self, location: Location, days: int) -> list[AQIRecord]:
        raise NotImplementedError

    def is_stale(self, record: AQIRecord) -> bool:
        raise NotImplementedError
