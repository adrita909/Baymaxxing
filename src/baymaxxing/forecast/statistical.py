from collections import defaultdict
from datetime import datetime, timedelta

from baymaxxing.services.aqi_service import category_for

from .base import Forecast, ForecastPoint, ForecastStrategy, ForecastUnavailableError

HORIZON = 24
HALF_LIFE = 6
MIN_FOR_PROFILE = 24
MAX_AQI = 500


class StatisticalForecastStrategy(ForecastStrategy):
    name = "statistical"

    def forecast(self, history, now=None):
        readings = self._clean(history)
        if not readings:
            raise ForecastUnavailableError("no history available")

        readings.sort(key=lambda item: item[0])
        latest_time, latest_aqi = readings[-1]
        start = (now or latest_time).replace(minute=0, second=0, microsecond=0)

        overall = sum(value for _, value in readings) / len(readings)
        profile = self._hourly_profile(readings) if len(readings) >= MIN_FOR_PROFILE else {}

        points = []
        for step in range(1, HORIZON + 1):
            moment = start + timedelta(hours=step)
            baseline = profile.get(moment.hour, overall)
            weight = 0.5 ** (step / HALF_LIFE)
            value = weight * latest_aqi + (1 - weight) * baseline
            value = int(round(min(max(value, 0), MAX_AQI)))
            points.append(ForecastPoint(moment, value, category_for(value)))
        return Forecast(points, self.name, now or latest_time)

    @staticmethod
    def _clean(history):
        cleaned = []
        for item in history or []:
            try:
                stamp, value = item
            except (TypeError, ValueError):
                continue
            if isinstance(stamp, datetime) and isinstance(value, (int, float)) and 0 <= value <= 1000:
                cleaned.append((stamp, float(value)))
        return cleaned

    @staticmethod
    def _hourly_profile(readings):
        buckets = defaultdict(list)
        for stamp, value in readings:
            buckets[stamp.hour].append(value)
        return {hour: sum(values) / len(values) for hour, values in buckets.items()}
