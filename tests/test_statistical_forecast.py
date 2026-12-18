from datetime import datetime, timedelta

import pytest

from baymaxxing.forecast.base import ForecastUnavailableError
from baymaxxing.forecast.statistical import StatisticalForecastStrategy

BASE = datetime(2026, 12, 1, 0, 0)


def series(days, fn):
    return [(BASE + timedelta(hours=i), fn(i % 24)) for i in range(days * 24)]


def test_empty_history_raises():
    with pytest.raises(ForecastUnavailableError):
        StatisticalForecastStrategy().forecast([])


def test_garbage_history_raises():
    with pytest.raises(ForecastUnavailableError):
        StatisticalForecastStrategy().forecast([None, ("x", 1), (BASE, "y"), (BASE, -4)])


def test_returns_24_hourly_points_labelled():
    result = StatisticalForecastStrategy().forecast(series(3, lambda h: 100))
    assert len(result.points) == 24
    assert result.source == "statistical"
    gaps = {b.time - a.time for a, b in zip(result.points, result.points[1:])}
    assert gaps == {timedelta(hours=1)}


def test_constant_history_gives_flat_forecast():
    result = StatisticalForecastStrategy().forecast(series(3, lambda h: 100))
    assert {p.aqi for p in result.points} == {100}


def test_single_reading_still_forecasts():
    result = StatisticalForecastStrategy().forecast([(BASE, 80)])
    assert len(result.points) == 24
    assert {p.aqi for p in result.points} == {80}


def test_daily_pattern_is_followed_later_in_horizon():
    history = series(5, lambda h: 200 if 6 <= h < 12 else 60)
    result = StatisticalForecastStrategy().forecast(history)
    by_hour = {p.time.hour: p.aqi for p in result.points}
    assert by_hour[9] > by_hour[3]
    assert by_hour[9] > 150


def test_starts_close_to_latest_reading():
    history = series(5, lambda h: 60) + [(BASE + timedelta(hours=120), 220)]
    result = StatisticalForecastStrategy().forecast(history)
    assert result.points[0].aqi > result.points[-1].aqi
    assert result.points[0].aqi > 140


def test_values_are_clamped():
    result = StatisticalForecastStrategy().forecast([(BASE, 900)])
    assert max(p.aqi for p in result.points) <= 500
