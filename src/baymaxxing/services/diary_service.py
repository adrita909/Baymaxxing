from __future__ import annotations

from datetime import date
from ..data.repository import DatabaseRepository
from ..domain.models import ExposureRecord, User


class ExposureDiaryService:

    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    def add(self, user: User, record: ExposureRecord) -> None:
        raise NotImplementedError

    def update(self, user: User, record: ExposureRecord) -> None:
        raise NotImplementedError

    def delete(self, user: User, record_id: int) -> None:
        raise NotImplementedError

    def list(self, user: User) -> list[ExposureRecord]:
        raise NotImplementedError

    def daily_summary(self, user: User, day: date) -> dict:
        raise NotImplementedError

    def weekly_summary(self, user: User, week_start: date) -> dict:
        raise NotImplementedError
