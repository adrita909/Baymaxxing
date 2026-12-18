from __future__ import annotations

from ..data.repository import DatabaseRepository
from ..domain.models import Forecast, Location
from .base import ForecastStrategy


class StatisticalForecastStrategy(ForecastStrategy):

    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    def is_available(self, location: Location) -> bool:
        raise NotImplementedError

    def predict(self, location: Location) -> Forecast:
        raise NotImplementedError
