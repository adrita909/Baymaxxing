"""S3-02: train and validate the ML forecast model (FR-05, FR-06).

A scikit-learn HistGradientBoostingRegressor is trained on the S3-01
dataset (lag/rolling features, next-hour AQI target) built from the
location's stored history. The 24-hour forecast is produced by
applying the one-hour model repeatedly, feeding each prediction back
into the lag features.

Validation uses the chronological held-out test split from S3-01 and
reports MAE/RMSE for the model and for a persistence baseline
(next hour = current hour). Metrics are recorded by ``evaluate()``;
accuracy is whatever the held-out data says and is not overstated.
If scikit-learn is not installed or history is too short, the
strategy reports itself unavailable so S3-03 can fall back.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ..data.repository import DatabaseRepository
from ..domain.models import Forecast, ForecastPoint, Location
from .base import ForecastStrategy, ForecastUnavailableError
from .dataset import build_dataset, clean_readings, collect_history, train_test_split

METHOD = "ml"
HORIZON_HOURS = 24
MIN_SAMPLES = 50
MAX_AQI = 500
MAX_HISTORY_AGE = timedelta(hours=48)


@dataclass(frozen=True)
class ModelMetrics:
    """Held-out validation result for one location's history."""
    samples: int
    test_samples: int
    mae: float
    rmse: float
    baseline_mae: float
    baseline_rmse: float


def _make_model():
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(
        max_iter=200, learning_rate=0.06, max_depth=3, random_state=42)


def _metrics(actual: list[float], predicted: list[float]) -> tuple[float, float]:
    errors = [a - p for a, p in zip(actual, predicted)]
    mae = sum(abs(e) for e in errors) / len(errors)
    rmse = math.sqrt(sum(e * e for e in errors) / len(errors))
    return mae, rmse


def evaluate(records) -> ModelMetrics:
    """Train on the early split, score MAE/RMSE on held-out later data."""
    dataset = build_dataset(records)
    if len(dataset) < MIN_SAMPLES:
        raise ForecastUnavailableError(
            f"need at least {MIN_SAMPLES} samples, have {len(dataset)}")
    train, test = train_test_split(dataset, test_ratio=0.2)
    model = _make_model()
    model.fit(train.features, train.targets)
    predicted = [float(v) for v in model.predict(test.features)]
    mae, rmse = _metrics(test.targets, predicted)
    baseline = [row[0] for row in test.features]
    baseline_mae, baseline_rmse = _metrics(test.targets, baseline)
    return ModelMetrics(
        samples=len(dataset), test_samples=len(test),
        mae=round(mae, 2), rmse=round(rmse, 2),
        baseline_mae=round(baseline_mae, 2),
        baseline_rmse=round(baseline_rmse, 2))


class MLForecastStrategy(ForecastStrategy):
    """ML forecast trained on the location's own stored history."""

    def __init__(self, repository: DatabaseRepository, clock=None) -> None:
        self._repository = repository
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _records(self, location: Location):
        return collect_history(
            self._repository, location.location_id, days=90,
            now=self._clock())

    def is_available(self, location: Location) -> bool:
        try:
            import sklearn  # noqa: F401
        except ImportError:
            return False
        records = self._records(location)
        cleaned = clean_readings(records)
        if not cleaned:
            return False
        # S4-07 regression fix: never present a forecast anchored to
        # stale history as the next 24 hours.
        now = self._clock()
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        last = cleaned[-1][0]
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        if now - last > MAX_HISTORY_AGE:
            return False
        return len(build_dataset(records)) >= MIN_SAMPLES

    def predict(self, location: Location) -> Forecast:
        records = self._records(location)
        dataset = build_dataset(records)
        if len(dataset) < MIN_SAMPLES:
            raise ForecastUnavailableError(location.name)
        model = _make_model()
        model.fit(dataset.features, dataset.targets)

        cleaned = clean_readings(records)
        history = [float(aqi) for _time, aqi in cleaned]
        now = self._clock()
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        last = cleaned[-1][0]
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        if now - last > MAX_HISTORY_AGE:
            raise ForecastUnavailableError(location.name)
        # Points must be the NEXT 24 hours. When history ends hours
        # ago, iterate the one-hour model through the gap first so
        # timestamps never fall in the past.
        first = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        gap = max(0, int((first - last).total_seconds() // 3600) - 1)
        points: list[ForecastPoint] = []
        for step in range(1, gap + HORIZON_HOURS + 1):
            moment = last + timedelta(hours=step - 1)
            window_24 = history[-24:]
            angle = 2 * math.pi * moment.hour / 24
            row = [[
                history[-1], history[-2], history[-3],
                sum(history[-3:]) / 3,
                sum(window_24) / len(window_24),
                math.sin(angle), math.cos(angle),
                float(moment.weekday()),
            ]]
            value = float(model.predict(row)[0])
            value = min(max(value, 0.0), float(MAX_AQI))
            history.append(value)
            if step > gap:
                points.append(ForecastPoint(
                    first + timedelta(hours=step - gap - 1), round(value)))
        return Forecast(location.location_id, now, METHOD, points)
