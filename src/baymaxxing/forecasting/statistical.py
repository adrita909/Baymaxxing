from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from ..data.repository import DatabaseRepository
from ..domain.models import Forecast, ForecastPoint, Location
from .base import ForecastStrategy, ForecastUnavailableError

METHOD = "statistical"
HORIZON_HOURS = 24
LOOKBACK_DAYS = 14
HALF_LIFE_HOURS = 6
MIN_FOR_PROFILE = 24
MAX_AQI = 500
MAX_HISTORY_AGE = timedelta(hours=48)


def _utc(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


class StatisticalForecastStrategy(ForecastStrategy):

    def __init__(
        self,
        repository: DatabaseRepository,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def is_available(self, location: Location) -> bool:
        return bool(self._history(location, _utc(self._clock())))

    def predict(self, location: Location) -> Forecast:
        now = _utc(self._clock())
        history = self._history(location, now)
        if not history:
            raise ForecastUnavailableError(location.name)

        latest_time, latest_aqi = history[-1]
        overall = sum(value for _, value in history) / len(history)
        profile = self._hourly_profile(history) if len(history) >= MIN_FOR_PROFILE else {}

        start = now.replace(minute=0, second=0, microsecond=0)
        points = []
        for step in range(1, HORIZON_HOURS + 1):
            moment = start + timedelta(hours=step)
            baseline = profile.get(moment.hour, overall)
            age = max((moment - latest_time).total_seconds() / 3600, 0.0)
            weight = 0.5 ** (age / HALF_LIFE_HOURS)
            value = weight * latest_aqi + (1 - weight) * baseline
            points.append(ForecastPoint(moment, round(min(max(value, 0), MAX_AQI))))
        return Forecast(location.location_id, now, METHOD, points)

    def _history(self, location: Location, now: datetime) -> list[tuple[datetime, int]]:
        since = now - timedelta(days=LOOKBACK_DAYS)
        records = self._repository.readings_since(location.location_id, since)
        history = [
            (_utc(record.time), min(record.aqi, MAX_AQI))
            for record in records
            if record.aqi is not None and 0 <= record.aqi
            and _utc(record.time) <= now
        ]
        history.sort(key=lambda item: item[0])
        # Same staleness guard as ML: old readings must not be
        # presented as a next-24-hours forecast.
        if history and now - history[-1][0] > MAX_HISTORY_AGE:
            return []
        return history

    @staticmethod
    def _hourly_profile(history: list[tuple[datetime, int]]) -> dict[int, float]:
        buckets: dict[int, list[int]] = defaultdict(list)
        for moment, value in history:
            buckets[moment.hour].append(value)
        return {hour: sum(values) / len(values) for hour, values in buckets.items()}
