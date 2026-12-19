"""S3-07 / FR-09: safe-time planner.

Given a forecast, find the comparatively lower-AQI periods (TC-07).
Algorithm: slide a window (default 2 hours) over the hourly points,
score each window by its average AQI, then greedily keep the best
non-overlapping windows. Results are returned in chronological order
for display. "Safer" is always comparative - the GUI shows a
limitations note that conditions may change and lower AQI does not
guarantee safe air.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from ..domain.models import Forecast, ForecastPoint


@dataclass(frozen=True)
class SaferWindow:
    """A contiguous comparatively lower-AQI period."""

    start: datetime
    end: datetime  # exclusive: one hour after the last point in the window
    average_aqi: float
    minimum_aqi: int
    points: tuple[ForecastPoint, ...]


class SafeTimePlanner:
    def __init__(self, window_hours: int = 2, max_windows: int = 3) -> None:
        if window_hours < 1:
            raise ValueError("window_hours must be at least 1")
        if max_windows < 1:
            raise ValueError("max_windows must be at least 1")
        self.window_hours = window_hours
        self.max_windows = max_windows

    def safer_windows(self, forecast: Forecast | None) -> list[SaferWindow]:
        """Best non-overlapping lower-AQI windows, chronological order."""
        points = self._clean_points(forecast)
        if not points:
            return []
        width = min(self.window_hours, len(points))
        candidates: list[SaferWindow] = []
        for index in range(len(points) - width + 1):
            chunk = tuple(points[index : index + width])
            # Only treat truly consecutive hours as one period.
            if any(
                later.time - earlier.time != timedelta(hours=1)
                for earlier, later in zip(chunk, chunk[1:])
            ):
                continue
            candidates.append(
                SaferWindow(
                    start=chunk[0].time,
                    end=chunk[-1].time + timedelta(hours=1),
                    average_aqi=sum(p.aqi for p in chunk) / len(chunk),
                    minimum_aqi=min(p.aqi for p in chunk),
                    points=chunk,
                )
            )
        if not candidates:
            # No consecutive run long enough: fall back to the single
            # lowest-AQI hour rather than suggesting nothing.
            best = min(points, key=lambda p: (p.aqi, p.time))
            return [
                SaferWindow(
                    start=best.time,
                    end=best.time + timedelta(hours=1),
                    average_aqi=float(best.aqi),
                    minimum_aqi=best.aqi,
                    points=(best,),
                )
            ]
        chosen: list[SaferWindow] = []
        for candidate in sorted(candidates, key=lambda w: (w.average_aqi, w.start)):
            if len(chosen) >= self.max_windows:
                break
            if any(candidate.start < w.end and w.start < candidate.end for w in chosen):
                continue  # overlaps an already chosen, better window
            chosen.append(candidate)
        return sorted(chosen, key=lambda w: w.start)

    def safer_periods(self, forecast: Forecast | None) -> list[ForecastPoint]:
        """Hourly points inside the safer windows (original stub API)."""
        return [point for window in self.safer_windows(forecast) for point in window.points]

    @staticmethod
    def _clean_points(forecast: Forecast | None) -> list[ForecastPoint]:
        if forecast is None or not forecast.points:
            return []
        valid = [replace(p, aqi=min(p.aqi, 500)) for p in forecast.points
                 if p.aqi is not None and p.aqi >= 0]
        # De-duplicate by timestamp (keep first) and sort chronologically.
        seen: dict[datetime, ForecastPoint] = {}
        for point in sorted(valid, key=lambda p: p.time):
            seen.setdefault(point.time, point)
        return list(seen.values())
