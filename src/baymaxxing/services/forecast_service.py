"""S3-03: automatic forecast method selector with source label.

Selection order, by availability and validation (TC-04):

1. ML model, when it is available *and* its held-out validation MAE
   is no worse than the persistence baseline (S3-02 metrics);
2. provider forecast (Open-Meteo), when the provider returns one;
3. statistical baseline from stored history.

A method that fails at prediction time falls through to the next
one. The returned Forecast keeps its method/source label ("ml",
"Open-Meteo" or "statistical"), which the forecast screen displays.
When no method can produce a forecast, None is returned and the
screen shows its unavailable state; values are never invented.

Limitations: validation uses the location's own stored history, so
on sparse history ML is skipped rather than trusted; provider data
is modelled, not measured; the statistical method only repeats
recent patterns. See docs/ml-model.md and docs/ml-dataset.md.
"""
from __future__ import annotations

from ..domain.models import Forecast, Location
from ..forecasting.base import ForecastStrategy, ForecastUnavailableError
from ..forecasting.ml import MLForecastStrategy, evaluate


class ForecastService:
    """Pick the best available forecast method for a location."""

    def __init__(self, strategies: list[ForecastStrategy]) -> None:
        self._strategies = strategies

    def forecast(self, location: Location) -> Forecast | None:
        for strategy in self._strategies:
            try:
                if not strategy.is_available(location):
                    continue
                if isinstance(strategy, MLForecastStrategy) \
                        and not self._ml_validated(strategy, location):
                    continue
                return strategy.predict(location)
            except Exception:
                # S4-07 regression fix: a malformed provider payload or
                # ML error must fall through to the next method, not
                # abort the whole selector chain.
                continue
        return None

    @staticmethod
    def _ml_validated(strategy: MLForecastStrategy, location: Location) -> bool:
        """True only when held-out ML MAE beats the persistence baseline."""
        try:
            metrics = evaluate(strategy._records(location))
        except ForecastUnavailableError:
            return False
        return metrics.mae <= metrics.baseline_mae
