from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timezone

from ..data.repository import DatabaseRepository
from ..domain.aqi_category import CATEGORY_LIMITS, category_for
from ..domain.models import AQIRecord, Location
from ..providers.base import AQIProvider, ProviderError
from .aqi_status import POLLUTANT_FIELDS, AQIResult, DataStatus, is_stale

__all__ = ["AQIService", "CATEGORY_LIMITS", "category_for"]

log = logging.getLogger(__name__)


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
            record = self._fetch(location)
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
                return self._clean(self._provider.fetch_current(location),
                                   location)
            except ProviderError as error:
                last = error
                if attempt < self._retries:
                    time.sleep(self._backoff * 2 ** attempt)
        raise last

    def _clean(self, record: AQIRecord,
               location: Location | None = None) -> AQIRecord:
        if not isinstance(record, AQIRecord):
            raise ProviderError("invalid response")
        if location is not None and record.location_id != location.location_id:
            raise ProviderError("response for wrong location")
        moment = record.time
        if not isinstance(moment, datetime):
            raise ProviderError("invalid timestamp")
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        # A reading from the future is a provider/clock error, never
        # FRESH, and must not poison the cache as "latest".
        if moment > self._clock():
            raise ProviderError("future-dated response")
        aqi = record.aqi
        if aqi is not None:
            if isinstance(aqi, bool) or not isinstance(aqi, (int, float)) \
                    or not math.isfinite(aqi) or aqi < 0:
                raise ProviderError("invalid aqi value")
            if aqi > 500:
                raise ValueError('AQI out of range')
            aqi = round(aqi)
        cleaned = {}
        for name in POLLUTANT_FIELDS:
            value = getattr(record, name)
            if value is None or isinstance(value, bool) \
                    or not isinstance(value, (int, float)) \
                    or not math.isfinite(value) or value < 0:
                cleaned[name] = None
            else:
                cleaned[name] = float(value)
        cleaned_record = replace(record, time=moment, aqi=aqi, **cleaned)
        if cleaned_record == record:
            cleaned_record = record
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
        if record is not None:
            try:
                record = self._clean(record, location)
            except ProviderError:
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
