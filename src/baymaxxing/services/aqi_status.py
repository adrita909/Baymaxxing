from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional

STALE_AFTER = timedelta(hours=3)
POLLUTANTS = ("pm25", "pm10", "co", "no2", "so2", "o3")


class DataStatus(Enum):
    FRESH = "fresh"
    PARTIAL = "partial"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


@dataclass
class AQIResult:
    status: DataStatus
    aqi: Optional[int] = None
    category: Optional[str] = None
    pollutants: dict = field(default_factory=dict)
    timestamp: Optional[datetime] = None
    missing: list = field(default_factory=list)
    message_key: str = ""
    from_cache: bool = False


def is_stale(ts, now=None):
    if ts is None:
        return True
    now = now or datetime.now(timezone.utc)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return now - ts > STALE_AFTER
