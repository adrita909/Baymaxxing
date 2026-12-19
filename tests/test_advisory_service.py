"""S3-06 profile-adjusted advice tests (TC-06 shape)."""
import unittest

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import ProfileType
from baymaxxing.services.advisory_service import (
    AdvisoryError,
    HealthAdvisoryService,
    category_for_aqi,
)
from baymaxxing.services.translator import Translator


class AdvisoryServiceTest(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.advisory = HealthAdvisoryService(repository=self.repo)

    def tearDown(self):
        self.repo.close()

    def test_us_aqi_categories(self):
        cases = [
            (0, "Good"), (50, "Good"), (51, "Moderate"), (100, "Moderate"),
            (101, "Unhealthy for Sensitive Groups"), (150, "Unhealthy for Sensitive Groups"),
            (151, "Unhealthy"), (201, "Very Unhealthy"), (301, "Hazardous"),
            (500, "Hazardous"),
        ]
        for aqi, expected in cases:
            with self.subTest(aqi=aqi):
                self.assertEqual(category_for_aqi(aqi), expected)

    def test_sensitive_profiles_warn_at_lower_aqi(self):
        self.assertLess(
            self.advisory.threshold_for(ProfileType.RESPIRATORY),
            self.advisory.threshold_for(ProfileType.GENERAL),
        )
        sensitive = self.advisory.advise(120, ProfileType.RESPIRATORY, "en")
        general = self.advisory.advise(120, ProfileType.GENERAL, "en")
        self.assertIn("Warning:", sensitive)
        self.assertNotIn("Warning:", general)
        self.assertIn("medication", sensitive)  # profile-specific note

    def test_every_profile_has_a_threshold_and_advice(self):
        for profile_type in ProfileType:
            with self.subTest(profile=profile_type):
                expected = 151 if profile_type is ProfileType.GENERAL else 101
                self.assertEqual(self.advisory.threshold_for(profile_type), expected)
                self.assertEqual(
                    self.advisory.is_warning(expected, profile_type), True)
                self.assertEqual(
                    self.advisory.is_warning(expected - 1, profile_type), False)
                self.assertIn("AQI 120", self.advisory.advise(120, profile_type, "en"))

    def test_thresholds_come_from_the_table_and_can_be_edited(self):
        self.assertEqual(self.repo.get_threshold(ProfileType.CHILD), 101)
        self.repo.set_threshold(ProfileType.CHILD, 80)
        self.assertEqual(self.advisory.threshold_for(ProfileType.CHILD), 80)
        # Re-seeding (e.g. next startup) must not overwrite the edit.
        HealthAdvisoryService(repository=self.repo)
        self.assertEqual(self.repo.get_threshold(ProfileType.CHILD), 80)

    def test_bangla_advice_and_disclaimer(self):
        text = self.advisory.advise(180, ProfileType.ELDERLY, "bn")
        self.assertIn("অস্বাস্থ্যকর", text)
        self.assertIn("রোগ নির্ণয় নয়", text)  # non-diagnostic disclaimer
        english = self.advisory.advise(180, ProfileType.ELDERLY, "en")
        self.assertIn("not medical advice", english)

    def test_invalid_aqi_rejected_and_stub_constructor_still_works(self):
        for bad in (-1, 501, "high", None):
            with self.subTest(aqi=bad):
                with self.assertRaises(AdvisoryError):
                    self.advisory.advise(bad, ProfileType.GENERAL, "en")
        # Original stub signature: HealthAdvisoryService(translator)
        legacy = HealthAdvisoryService(Translator())
        self.assertIn("Good", legacy.advise(40, ProfileType.GENERAL, "en"))


if __name__ == "__main__":
    unittest.main()
