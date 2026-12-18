from __future__ import annotations

from ..providers.base import AQIProvider
from ..domain.models import Forecast, Location
from .base import ForecastStrategy


class ExternalForecastStrategy(ForecastStrategy):

    def __init__(self, provider: AQIProvider) -> None:
        self._provider = provider

    def is_available(self, location: Location) -> bool:
        raise NotImplementedError

    def predict(self, location: Location) -> Forecast:
        raise NotImplementedError
