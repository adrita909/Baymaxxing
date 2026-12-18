from __future__ import annotations

import json
import math
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Callable

from ..domain.models import AQIRecord, Forecast, ForecastPoint, Location
from .base import AQIProvider, ProviderError

BASE_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
ATTRIBUTION = "Air quality data by Open-Meteo.com (CC BY 4.0), from Copernicus Atmosphere Monitoring Service"
METHOD_NAME = "Open-Meteo"
MAX_HISTORY_DAYS = 92
FORECAST_HOURS = 24
POLLUTANTS = {
    "pm2_5": "pm25",
    "pm10": "pm10",
    "carbon_monoxide": "co",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "ozone": "o3",
}
VARIABLES = ["us_aqi", *POLLUTANTS]

HttpGet = Callable[[str], dict]


def default_http_get(url: str, timeout: float = 10.0) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return json.load(response)
    except (OSError, ValueError) as error:
        raise ProviderError(f"Request failed: {error}") from error


def _number(value) -> float | None:
    """Provider numbers must be real JSON numbers (not bool/str/list)."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProviderError("malformed provider payload")
    number = float(value)
    if not math.isfinite(number):
        raise ProviderError("malformed provider payload")
    return number


def _parse_time(text: str) -> datetime:
    if not isinstance(text, str):
        raise ProviderError("malformed provider payload")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise ProviderError("malformed provider payload") from None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _has_data(record: AQIRecord) -> bool:
    values = [record.aqi, record.pm25, record.pm10, record.co, record.no2, record.so2, record.o3]
    return any(value is not None for value in values)


def _record(location_id: int, time_text: str, values: dict) -> AQIRecord:
    if not isinstance(values, dict):
        raise ProviderError("malformed provider payload")
    aqi = _number(values.get("us_aqi"))
    if aqi is not None:
        # App domain is 0-500 everywhere (advisory/diary/admin).
        aqi = min(max(aqi, 0.0), 500.0)
    return AQIRecord(
        location_id=location_id,
        time=_parse_time(time_text),
        aqi=None if aqi is None else round(aqi),
        pm25=_number(values.get("pm2_5")),
        pm10=_number(values.get("pm10")),
        co=_number(values.get("carbon_monoxide")),
        no2=_number(values.get("nitrogen_dioxide")),
        so2=_number(values.get("sulphur_dioxide")),
        o3=_number(values.get("ozone")),
    )


class OpenMeteoProvider(AQIProvider):
    def __init__(
        self,
        http_get: HttpGet = default_http_get,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._http_get = http_get
        self._now = now

    def _request(self, location: Location, **params) -> dict:
        if location.latitude is None or location.longitude is None:
            raise ProviderError(f"{location.name} has no coordinates")
        query = {"latitude": location.latitude, "longitude": location.longitude, "timezone": "GMT", **params}
        data = self._http_get(f"{BASE_URL}?{urllib.parse.urlencode(query, safe=',')}")
        if not isinstance(data, dict) or data.get("error"):
            reason = data.get("reason") if isinstance(data, dict) else "unexpected response"
            raise ProviderError(f"Provider error: {reason}")
        return data

    def _hourly(self, location: Location, data: dict) -> list[AQIRecord]:
        hourly = data.get("hourly") or {}
        if not isinstance(hourly, dict):
            raise ProviderError("malformed provider payload")
        times = hourly.get("time") or []
        if not isinstance(times, list):
            raise ProviderError("malformed provider payload")
        records = []
        for index, time_text in enumerate(times):
            values = {}
            for name in VARIABLES:
                series = hourly.get(name) or []
                if not isinstance(series, list):
                    raise ProviderError("malformed provider payload")
                values[name] = series[index] if index < len(series) else None
            records.append(_record(location.location_id, time_text, values))
        return records

    def fetch_current(self, location: Location) -> AQIRecord:
        data = self._request(location, current=",".join(VARIABLES))
        block = data.get("current")
        if not isinstance(block, dict) or not block or "time" not in block:
            raise ProviderError("No current data returned")
        record = _record(location.location_id, block["time"], block)
        if not _has_data(record):
            raise ProviderError("No current data returned")
        return record

    def fetch_forecast(self, location: Location) -> Forecast | None:
        data = self._request(location, hourly="us_aqi", forecast_days=2)
        start = self._now().replace(minute=0, second=0, microsecond=0)
        points = [
            ForecastPoint(record.time, record.aqi)
            for record in self._hourly(location, data)
            if record.time >= start and record.aqi is not None
        ][:FORECAST_HOURS]
        if not points:
            return None
        return Forecast(location.location_id, self._now(), METHOD_NAME, points)

    def fetch_history(self, location: Location, days: int) -> list[AQIRecord]:
        days = max(1, min(days, MAX_HISTORY_DAYS))
        data = self._request(location, hourly=",".join(VARIABLES), past_days=days, forecast_days=1)
        now = self._now()
        return [
            record
            for record in self._hourly(location, data)
            if record.time <= now and _has_data(record)
        ]
