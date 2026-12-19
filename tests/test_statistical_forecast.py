from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from baymaxxing.domain.models import AQIRecord, Location
from baymaxxing.forecasting.base import ForecastUnavailableError
from baymaxxing.forecasting.statistical import StatisticalForecastStrategy

LOCATION = Location(1, "Dhaka", "Dhaka")
START = datetime(2026, 12, 1, tzinfo=timezone.utc)


class StubRepository:
    def __init__(self, records):
        self._records = records

    def readings_since(self, location_id, since):
        return [
            record
            for record in self._records
            if record.location_id == location_id and record.time >= since
        ]


def hourly(days, value_for_hour):
    return [
        AQIRecord(1, START + timedelta(hours=i), aqi=value_for_hour(i % 24))
        for i in range(days * 24)
    ]


def strategy(records, now):
    return StatisticalForecastStrategy(StubRepository(records), clock=lambda: now)


def test_no_readings_means_unavailable():
    engine = strategy([], START)
    assert not engine.is_available(LOCATION)
    with pytest.raises(ForecastUnavailableError):
        engine.predict(LOCATION)


def test_old_readings_are_ignored():
    records = [AQIRecord(1, START - timedelta(days=20), aqi=100)]
    assert not strategy(records, START).is_available(LOCATION)


def test_readings_without_aqi_are_ignored():
    records = [AQIRecord(1, START, aqi=None, pm25=40.0)]
    assert not strategy(records, START).is_available(LOCATION)


def test_forecast_shape():
    records = hourly(3, lambda hour: 100)
    now = START + timedelta(days=3)
    result = strategy(records, now).predict(LOCATION)
    assert result.method == "statistical"
    assert result.location_id == 1
    assert result.created_at == now
    assert len(result.points) == 24
    gaps = {b.time - a.time for a, b in zip(result.points, result.points[1:])}
    assert gaps == {timedelta(hours=1)}


def test_constant_history_gives_flat_forecast():
    records = hourly(3, lambda hour: 100)
    result = strategy(records, START + timedelta(days=3)).predict(LOCATION)
    assert {point.aqi for point in result.points} == {100}


def test_single_reading_still_forecasts():
    records = [AQIRecord(1, START, aqi=80)]
    result = strategy(records, START).predict(LOCATION)
    assert len(result.points) == 24
    assert {point.aqi for point in result.points} == {80}


def test_daily_pattern_is_followed():
    records = hourly(5, lambda hour: 200 if 6 <= hour < 12 else 60)
    result = strategy(records, START + timedelta(days=5)).predict(LOCATION)
    by_hour = {point.time.hour: point.aqi for point in result.points}
    assert by_hour[9] > 150
    assert by_hour[9] > by_hour[3]


def test_forecast_starts_near_latest_reading():
    records = hourly(5, lambda hour: 60)
    latest_time = START + timedelta(days=5)
    records.append(AQIRecord(1, latest_time, aqi=220))
    result = strategy(records, latest_time).predict(LOCATION)
    assert result.points[0].aqi > 140
    assert result.points[0].aqi > result.points[-1].aqi


def test_values_are_clamped():
    records = [AQIRecord(1, START, aqi=900)]
    result = strategy(records, START).predict(LOCATION)
    assert max(point.aqi for point in result.points) <= 500
