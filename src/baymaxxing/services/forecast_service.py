from __future__ import annotations

from ..domain.models import Forecast, Location
from ..forecasting.base import ForecastStrategy


class ForecastService:

    def __init__(self, strategies: list[ForecastStrategy]) -> None:
        self._strategies = strategies

    def forecast(self, location: Location) -> Forecast | None:
        raise NotImplementedError
