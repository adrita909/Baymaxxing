"""S3-03: provider (external) forecast strategy.

Wraps an AQIProvider's own forecast (Open-Meteo) as a
ForecastStrategy so the automatic selector can treat ML, provider
and statistical methods uniformly. The forecast keeps the provider's
method label (e.g. "Open-Meteo") as its source label.
"""
from __future__ import annotations

from ..providers.base import AQIProvider, ProviderError
from ..domain.models import Forecast, Location
from .base import ForecastStrategy, ForecastUnavailableError


class ExternalForecastStrategy(ForecastStrategy):

    def __init__(self, provider: AQIProvider) -> None:
        self._provider = provider

    def is_available(self, location: Location) -> bool:
        # Availability is only known by asking the provider; predict()
        # raises ForecastUnavailableError when it has no forecast, and
        # the selector then falls back to the next method.
        return self._provider is not None

    def predict(self, location: Location) -> Forecast:
        try:
            forecast = self._provider.fetch_forecast(location)
        except ProviderError as error:
            raise ForecastUnavailableError(str(error)) from error
        if forecast is None or not forecast.points:
            raise ForecastUnavailableError(location.name)
        return forecast
