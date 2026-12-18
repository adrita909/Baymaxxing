from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from baymaxxing.domain.models import AQIRecord, Location
from baymaxxing.providers.base import ProviderError
from baymaxxing.services.aqi_service import AQIService
from baymaxxing.services.aqi_status import DataStatus

LOCATION = Location(1, "Dhaka", "Dhaka", 23.8, 90.4)
NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


class StubRepository:
    def __init__(self, cached=None, fail=False):
        self.cached = cached
        self.fail = fail
        self.saved = []

    def latest_reading(self, location_id):
        if self.fail:
            raise RuntimeError("database locked")
        return self.cached

    def save_reading(self, record):
        self.saved.append(record)


class StubProvider:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = 0

    def fetch_current(self, location):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def reading(**changes):
    values = dict(
        location_id=1,
        time=NOW - timedelta(minutes=20),
        aqi=120,
        pm25=45.0,
        pm10=80.0,
        co=300.0,
        no2=10.0,
        so2=2.0,
        o3=30.0,
    )
    values.update(changes)
    return AQIRecord(**values)


def make(provider, repository=None):
    return AQIService(provider, repository or StubRepository(), retries=2, backoff=0, clock=lambda: NOW)


def test_fresh_reading_is_stored():
    repository = StubRepository()
    result = make(StubProvider(reading()), repository).get_current(LOCATION)
    assert result.status == DataStatus.FRESH
    assert result.category == "Unhealthy for Sensitive Groups"
    assert len(repository.saved) == 1


def test_missing_pollutants_stay_empty():
    record = reading(so2=None, o3=None)
    result = make(StubProvider(record)).get_current(LOCATION)
    assert result.status == DataStatus.PARTIAL
    assert result.record.so2 is None
    assert set(result.missing) == {"so2", "o3"}


def test_missing_aqi_has_no_category():
    result = make(StubProvider(reading(aqi=None))).get_current(LOCATION)
    assert result.status == DataStatus.PARTIAL
    assert result.category is None
    assert "aqi" in result.missing


def test_negative_pollutant_is_treated_as_missing():
    result = make(StubProvider(reading(pm10=-5.0))).get_current(LOCATION)
    assert result.record.pm10 is None
    assert "pm10" in result.missing


def test_old_reading_is_stale():
    record = reading(time=NOW - timedelta(hours=5))
    assert make(StubProvider(record)).get_current(LOCATION).status == DataStatus.STALE


def test_provider_failure_retries_then_uses_cache():
    provider = StubProvider(error=ProviderError("timeout"))
    cached = reading(time=NOW - timedelta(hours=8))
    result = make(provider, StubRepository(cached)).get_current(LOCATION)
    assert provider.calls == 3
    assert result.status == DataStatus.STALE
    assert result.from_cache
    assert result.record is cached


def test_failure_without_cache_is_unavailable():
    repository = StubRepository()
    result = make(StubProvider(error=ProviderError("timeout")), repository).get_current(LOCATION)
    assert result.status == DataStatus.UNAVAILABLE
    assert result.record is None
    assert repository.saved == []


def test_unexpected_error_does_not_crash():
    result = make(StubProvider(error=RuntimeError("boom"))).get_current(LOCATION)
    assert result.status == DataStatus.UNAVAILABLE


def test_cache_failure_does_not_crash():
    provider = StubProvider(error=ProviderError("timeout"))
    result = make(provider, StubRepository(fail=True)).get_current(LOCATION)
    assert result.status == DataStatus.UNAVAILABLE


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        reading(aqi=-5),
        reading(aqi=5000),
        reading(aqi=None, pm25=None, pm10=None, co=None, no2=None, so2=None, o3=None),
    ],
)
def test_invalid_responses_do_not_crash(bad):
    assert make(StubProvider(bad)).get_current(LOCATION).status == DataStatus.UNAVAILABLE
