import logging
import time
from datetime import datetime

from .aqi_errors import AQIInvalidResponseError, AQINoDataError, AQIProviderError
from .aqi_status import POLLUTANTS, AQIResult, DataStatus, is_stale

log = logging.getLogger(__name__)

CATEGORY_LIMITS = (
    (50, "Good"),
    (100, "Moderate"),
    (150, "Unhealthy for Sensitive Groups"),
    (200, "Unhealthy"),
    (300, "Very Unhealthy"),
)


def category_for(aqi):
    for limit, name in CATEGORY_LIMITS:
        if aqi <= limit:
            return name
    return "Hazardous"


class AQIService:
    def __init__(self, provider, repo, retries=2, backoff=1.0):
        self.provider = provider
        self.repo = repo
        self.retries = retries
        self.backoff = backoff

    def get_current(self, location):
        try:
            raw = self._fetch(location)
            result = self._parse(raw)
            self._store(location, result)
            return result
        except AQIProviderError as err:
            log.warning("AQI fetch failed for %s: %s", location, err)
        except Exception:
            log.exception("Unexpected AQI error for %s", location)
        return self._fallback(location)

    def _fetch(self, location):
        last = None
        for attempt in range(self.retries + 1):
            try:
                return self.provider.fetch_current(location)
            except AQINoDataError:
                raise
            except AQIProviderError as err:
                last = err
                if attempt < self.retries:
                    time.sleep(self.backoff * 2 ** attempt)
        raise last

    def _parse(self, raw):
        if not isinstance(raw, dict) or not raw:
            raise AQIInvalidResponseError("empty response")
        aqi = raw.get("aqi")
        if not isinstance(aqi, (int, float)) or not 0 <= aqi <= 1000:
            raise AQIInvalidResponseError("invalid aqi value")
        stamp = raw.get("timestamp")
        if not isinstance(stamp, datetime):
            raise AQIInvalidResponseError("missing timestamp")

        given = raw.get("pollutants") or {}
        pollutants, missing = {}, []
        for name in POLLUTANTS:
            value = given.get(name)
            if isinstance(value, (int, float)) and value >= 0:
                pollutants[name] = value
            else:
                pollutants[name] = None
                missing.append(name)

        if is_stale(stamp):
            status, key = DataStatus.STALE, "aqi.stale"
        elif missing:
            status, key = DataStatus.PARTIAL, "aqi.partial"
        else:
            status, key = DataStatus.FRESH, ""
        return AQIResult(status, int(aqi), category_for(aqi), pollutants, stamp, missing, key)

    def _fallback(self, location):
        try:
            cached = self.repo.get_latest_aqi(location)
        except Exception:
            log.exception("Cache read failed")
            cached = None
        if cached is None:
            return AQIResult(DataStatus.UNAVAILABLE, message_key="aqi.unavailable")
        return AQIResult(
            DataStatus.STALE,
            cached.aqi_value,
            category_for(cached.aqi_value),
            {"pm25": getattr(cached, "pm25", None)},
            cached.reading_time,
            [],
            "aqi.stale_cached",
            True,
        )

    def _store(self, location, result):
        try:
            self.repo.save_aqi(location, result)
        except Exception:
            log.exception("Could not cache reading")
