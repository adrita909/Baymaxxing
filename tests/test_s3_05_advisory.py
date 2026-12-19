"""S3-05: general AQI health advisory in Bangla and English."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PySide6.QtWidgets import QApplication

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.gui.main_window import MainWindow
from baymaxxing.services.advisory_service import (
    AdvisoryError,
    general_advisory,
)
from baymaxxing.services.auth_service import AuthService

app = QApplication.instance() or QApplication([])
BAND_VALUES = [25, 75, 125, 175, 250, 400]


@pytest.mark.parametrize("aqi", BAND_VALUES)
@pytest.mark.parametrize("language", ["en", "bn"])
def test_general_advisory_every_category_both_languages(aqi, language):
    result = general_advisory(aqi, language)
    assert result.aqi == aqi
    assert result.category
    assert result.advice
    assert result.tips  # local-context tips always present
    assert result.disclaimer


def test_general_advisory_languages_differ_and_disclaimer():
    english = general_advisory(175, "en")
    bangla = general_advisory(175, "bn")
    assert english.category == "Unhealthy"
    assert bangla.category != english.category
    assert "not medical advice" in english.disclaimer
    assert any("mask" in tip for tip in english.tips)


@pytest.mark.parametrize("bad", [-1, 501, "high", None, True])
def test_general_advisory_rejects_invalid_aqi(bad):
    with pytest.raises(AdvisoryError):
        general_advisory(bad, "en")


def test_advisory_screen_shows_general_guidance_and_language():
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    window = MainWindow(auth_service=AuthService(repo),
                        language="en", language_store={})
    window.navigate_to("advisory")
    assert window.advisory_screen.general_label.text()
    assert window.advisory_screen.general_title_label.text() == "General guidance"
    window.set_language("bn")
    assert window.advisory_screen.general_title_label.text() != "General guidance"
    assert window.advisory_screen.general_label.text()
