"""S3-02: ML forecast model training, validation and prediction."""
import math
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

pytest.importorskip("sklearn")

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import AQIRecord, Location
from baymaxxing.forecasting.base import ForecastUnavailableError
from baymaxxing.forecasting.ml import MLForecastStrategy, evaluate

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)


def synthetic_records(hours=240, location_id=1):
    records = []
    start = NOW - timedelta(hours=hours)
    for i in range(hours):
        aqi = round(120 + 40 * math.sin(2 * math.pi * (i % 24) / 24)
                    + (i % 7))
        records.append(AQIRecord(location_id, start + timedelta(hours=i),
                                 aqi=aqi))
    return records


def test_evaluate_records_held_out_metrics_vs_baseline():
    metrics = evaluate(synthetic_records())
    assert metrics.samples > 200
    assert metrics.test_samples > 0
    assert metrics.mae >= 0 and metrics.rmse >= metrics.mae
    assert metrics.baseline_mae > 0
    # On this smooth daily pattern the model should beat persistence.
    assert metrics.mae < metrics.baseline_mae


def test_evaluate_rejects_short_history():
    with pytest.raises(ForecastUnavailableError):
        evaluate(synthetic_records(hours=20))


def test_strategy_predicts_24_hours_with_ml_label():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    for record in synthetic_records(location_id=location.location_id):
        repo.save_reading(record)
    strategy = MLForecastStrategy(repo, clock=lambda: NOW)
    assert strategy.is_available(location)
    forecast = strategy.predict(location)
    assert forecast.method == "ml"
    assert len(forecast.points) == 24
    assert all(0 <= point.aqi <= 500 for point in forecast.points)
    times = [point.time for point in forecast.points]
    assert times == sorted(times)


def test_strategy_unavailable_without_history():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = repo.add_location("Khulna", "Khulna", 22.82, 89.55)
    strategy = MLForecastStrategy(repo, clock=lambda: NOW)
    assert not strategy.is_available(location)
    with pytest.raises(ForecastUnavailableError):
        strategy.predict(location)
