from datetime import datetime, timedelta, timezone

import pytest

from baymaxxing.services.aqi_errors import AQINoDataError, AQITimeoutError
from baymaxxing.services.aqi_service import AQIService
from baymaxxing.services.aqi_status import DataStatus


class StubRepo:
    def __init__(self, cached=None):
        self.cached = cached
        self.saved = []

    def get_latest_aqi(self, location):
        return self.cached

    def save_aqi(self, location, result):
        self.saved.append(result)


class StubProvider:
    def __init__(self, data=None, error=None):
        self.data = data
        self.error = error
        self.calls = 0

    def fetch_current(self, location):
        self.calls += 1
        if self.error:
            raise self.error
        return self.data


class CachedReading:
    aqi_value = 150
    pm25 = 60

    def __init__(self):
        self.reading_time = datetime.now(timezone.utc)


def sample(**overrides):
    data = {
        "aqi": 120,
        "timestamp": datetime.now(timezone.utc),
        "pollutants": {"pm25": 45, "pm10": 80, "co": 1, "no2": 10, "so2": 2, "o3": 30},
    }
    data.update(overrides)
    return data


def make(provider, repo=None):
    return AQIService(provider, repo or StubRepo(), retries=2, backoff=0)


def test_fresh_reading():
    assert make(StubProvider(sample())).get_current("Dhaka").status == DataStatus.FRESH


def test_missing_pollutants_stay_empty():
    data = sample()
    data["pollutants"].pop("so2")
    data["pollutants"]["o3"] = None
    result = make(StubProvider(data)).get_current("Dhaka")
    assert result.status == DataStatus.PARTIAL
    assert result.pollutants["so2"] is None
    assert set(result.missing) == {"so2", "o3"}


def test_old_reading_is_stale():
    old = datetime.now(timezone.utc) - timedelta(hours=5)
    result = make(StubProvider(sample(timestamp=old))).get_current("Dhaka")
    assert result.status == DataStatus.STALE


def test_timeout_retries_then_uses_cache():
    provider = StubProvider(error=AQITimeoutError())
    result = make(provider, StubRepo(CachedReading())).get_current("Dhaka")
    assert provider.calls == 3
    assert result.status == DataStatus.STALE
    assert result.from_cache


def test_timeout_without_cache_is_unavailable():
    result = make(StubProvider(error=AQITimeoutError())).get_current("Dhaka")
    assert result.status == DataStatus.UNAVAILABLE
    assert result.aqi is None


def test_no_data_is_not_retried():
    provider = StubProvider(error=AQINoDataError())
    make(provider).get_current("Dhaka")
    assert provider.calls == 1


@pytest.mark.parametrize("bad", [None, {}, sample(aqi=-5), sample(aqi="x"), sample(timestamp=None)])
def test_invalid_response_does_not_crash(bad):
    assert make(StubProvider(bad)).get_current("Dhaka").status == DataStatus.UNAVAILABLE
