from __future__ import annotations

from abc import ABC, abstractmethod
from ..domain.models import AQIRecord, Forecast, Location


class ProviderError(Exception):
    pass


class AQIProvider(ABC):

    @abstractmethod
    def fetch_current(self, location: Location) -> AQIRecord:
        raise NotImplementedError

    @abstractmethod
    def fetch_forecast(self, location: Location) -> Forecast | None:
        raise NotImplementedError

    @abstractmethod
    def fetch_history(self, location: Location, days: int) -> list[AQIRecord]:
        raise NotImplementedError
