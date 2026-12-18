from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timezone

from ..data.repository import DatabaseRepository
from ..domain.models import AQIRecord, Location
from ..providers.base import AQIProvider, ProviderError
from .aqi_status import POLLUTANT_FIELDS, AQIResult, DataStatus, is_stale

log = logging.getLogger(__name__)

CATEGORY_LIMITS = (
    (50, "Good"),
    (100, "Moderate"),
    (150, "Unhealthy for Sensitive Groups"),
    (200, "Unhealthy"),
    (300, "Very Unhealthy"),
)


def category_for(aqi: int) -> str:
    for limit, name in CATEGORY_LIMITS:
        if aqi <= limit:
            return name
    return "Hazardous"


class AQIService:
    def __init__(
        self,
        provider: AQIProvider,
        repository: DatabaseRepository,
        retries: int = 2,
        backoff: float = 1.0,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._retries = retries
        self._backoff = backoff
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def get_current(self, location: Location) -> AQIResult:
        try:
            record = self._clean(self._fetch(location))
        except ProviderError as error:
            log.warning("AQI fetch failed for %s: %s", location.name, error)
            return self._fallback(location)
        except Exception:
            log.exception("Unexpected AQI error for %s", location.name)
            return self._fallback(location)
        self._store(record)
        return self._result(record)

    def _fetch(self, location: Location) -> AQIRecord:
        last: ProviderError | None = None
        for attempt in range(self._retries + 1):
            try:
                return self._provider.fetch_current(location)
            except ProviderError as error:
                last = error
                if attempt < self._retries:
                    time.sleep(self._backoff * 2 ** attempt)
        raise last

    @staticmethod
    def _clean(record: AQIRecord) -> AQIRecord:
        if not isinstance(record, AQIRecord):
            raise ProviderError("invalid response")
        if record.aqi is not None and not 0 <= record.aqi <= 1000:
            raise ProviderError("invalid aqi value")
        cleaned = {
            name: None if getattr(record, name) is None or getattr(record, name) < 0 else getattr(record, name)
            for name in POLLUTANT_FIELDS
        }
        cleaned_record = replace(record, **cleaned)
        if cleaned_record.aqi is None and all(value is None for value in cleaned.values()):
            raise ProviderError("no usable values")
        return cleaned_record

    def _result(self, record: AQIRecord) -> AQIResult:
        missing = self._missing(record)
        if is_stale(record.time, self._clock()):
            status, key = DataStatus.STALE, "aqi.stale"
        elif missing:
            status, key = DataStatus.PARTIAL, "aqi.partial"
        else:
            status, key = DataStatus.FRESH, ""
        return AQIResult(status, record, self._category(record), missing, key)

    def _fallback(self, location: Location) -> AQIResult:
        try:
            record = self._repository.latest_reading(location.location_id)
        except Exception:
            log.exception("Cache read failed")
            record = None
        if record is None:
            return AQIResult(DataStatus.UNAVAILABLE, message_key="aqi.unavailable")
        return AQIResult(
            DataStatus.STALE,
            record,
            self._category(record),
            self._missing(record),
            "aqi.stale_cached",
            True,
        )

    def _store(self, record: AQIRecord) -> None:
        try:
            self._repository.save_reading(record)
        except Exception:
            log.exception("Could not cache reading")

    @staticmethod
    def _missing(record: AQIRecord) -> list[str]:
        missing = [name for name in POLLUTANT_FIELDS if getattr(record, name) is None]
        if record.aqi is None:
            missing.insert(0, "aqi")
        return missing

    @staticmethod
    def _category(record: AQIRecord) -> str | None:
        return None if record.aqi is None else category_for(record.aqi)
