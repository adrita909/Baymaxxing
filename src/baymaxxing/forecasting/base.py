from __future__ import annotations

from abc import ABC, abstractmethod
from ..domain.models import Forecast, Location


class ForecastUnavailableError(Exception):
    pass


class ForecastStrategy(ABC):

    @abstractmethod
    def is_available(self, location: Location) -> bool:
        raise NotImplementedError

    @abstractmethod
    def predict(self, location: Location) -> Forecast:
        raise NotImplementedError
