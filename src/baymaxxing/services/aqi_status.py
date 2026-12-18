from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum

from ..domain.models import AQIRecord

STALE_AFTER = timedelta(hours=3)
POLLUTANT_FIELDS = ("pm25", "pm10", "co", "no2", "so2", "o3")


class DataStatus(Enum):
    FRESH = "fresh"
    PARTIAL = "partial"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


@dataclass
class AQIResult:
    status: DataStatus
    record: AQIRecord | None = None
    category: str | None = None
    missing: list[str] = field(default_factory=list)
    message_key: str = ""
    from_cache: bool = False


def is_stale(moment: datetime, now: datetime) -> bool:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return now - moment > STALE_AFTER
