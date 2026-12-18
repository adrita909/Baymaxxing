from __future__ import annotations

from ..domain.models import Forecast, ForecastPoint


class SafeTimePlanner:

    def safer_periods(self, forecast: Forecast) -> list[ForecastPoint]:
        raise NotImplementedError
