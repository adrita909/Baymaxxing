from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List


class ForecastUnavailableError(Exception):
    pass


@dataclass
class ForecastPoint:
    time: datetime
    aqi: int
    category: str


@dataclass
class Forecast:
    points: List[ForecastPoint] = field(default_factory=list)
    source: str = ""
    generated_at: datetime = None


class ForecastStrategy(ABC):
    name = ""

    @abstractmethod
    def forecast(self, history, now=None):
        pass
