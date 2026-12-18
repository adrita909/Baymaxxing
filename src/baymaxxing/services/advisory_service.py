from __future__ import annotations

from ..domain.models import ProfileType
from .translator import Translator


class HealthAdvisoryService:

    def __init__(self, translator: Translator) -> None:
        self._translator = translator

    def advise(self, aqi: int, profile_type: ProfileType, language: str) -> str:
        raise NotImplementedError
