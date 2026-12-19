from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


class ProfileType(Enum):
    GENERAL = "general"
    CHILD = "child"
    ELDERLY = "elderly"
    PREGNANT = "pregnant"
    RESPIRATORY = "respiratory"
    HEART = "heart"
    OUTDOOR_WORKER = "outdoor_worker"


class Activity(Enum):
    WORK = "work"
    TRAVEL = "travel"
    RECREATION = "recreation"
    OTHER = "other"


@dataclass
class User:
    user_id: int
    name: str
    email: str
    password_hash: str
    language: str = "en"
    role: str = "user"  # OPT-01: 'user' or 'admin' (schema CHECK)


@dataclass
class HealthProfile:
    user_id: int
    profile_type: ProfileType = ProfileType.GENERAL


@dataclass(frozen=True)
class Location:
    location_id: int
    name: str
    division: str
    latitude: float | None = None
    longitude: float | None = None


@dataclass
class AQIRecord:

    location_id: int
    time: datetime
    aqi: int | None = None
    pm25: float | None = None
    pm10: float | None = None
    co: float | None = None
    no2: float | None = None
    so2: float | None = None
    o3: float | None = None


@dataclass
class ForecastPoint:
    time: datetime
    aqi: int


@dataclass
class Forecast:
    location_id: int
    created_at: datetime
    method: str
    points: list[ForecastPoint] = field(default_factory=list)


@dataclass
class ExposureRecord:
    record_id: int | None
    user_id: int
    date: date
    duration_minutes: int
    activity: Activity
    location_id: int
    aqi_ref: int | None = None
