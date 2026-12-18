import sqlite3
import unittest
from datetime import date, datetime, timedelta, timezone

from baymaxxing.data.repository import DatabaseRepository, DuplicateEmailError
from baymaxxing.domain.models import Activity, AQIRecord, ExposureRecord, ProfileType


class RepositoryTest(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.dhaka = self.repo.add_location("Dhaka", "Dhaka")
        self.user = self.repo.add_user("Test", "Test@Example.com", "hash")

    def tearDown(self):
        self.repo.close()

    def test_schema_can_run_twice(self):
        self.repo.initialise_schema()

    def test_user_email_is_unique_and_case_insensitive(self):
        self.assertEqual(self.repo.get_user_by_email("test@example.com").user_id, self.user.user_id)
        with self.assertRaises(DuplicateEmailError):
            self.repo.add_user("Other", "TEST@example.com", "hash")

    def test_profile_is_replaced_not_duplicated(self):
        self.repo.set_profile(self.user.user_id, ProfileType.CHILD)
        self.repo.set_profile(self.user.user_id, ProfileType.ELDERLY)
        self.assertEqual(self.repo.get_profile(self.user.user_id).profile_type, ProfileType.ELDERLY)

    def test_saved_locations(self):
        self.repo.save_location(self.user.user_id, self.dhaka.location_id)
        self.repo.save_location(self.user.user_id, self.dhaka.location_id)
        self.assertEqual(len(self.repo.saved_locations(self.user.user_id)), 1)
        self.repo.unsave_location(self.user.user_id, self.dhaka.location_id)
        self.assertEqual(self.repo.saved_locations(self.user.user_id), [])

    def test_locations_grouped_by_division(self):
        self.repo.add_location("Gazipur", "Dhaka")
        self.repo.add_location("Khulna", "Khulna")
        grouped = self.repo.locations_by_division()
        self.assertEqual(len(grouped["Dhaka"]), 2)
        self.assertEqual(len(grouped["Khulna"]), 1)

    def test_readings_keep_missing_values_as_none(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        old = now - timedelta(hours=5)
        self.repo.save_reading(AQIRecord(self.dhaka.location_id, old, aqi=90, pm25=30.0))
        self.repo.save_reading(AQIRecord(self.dhaka.location_id, now, aqi=150))
        latest = self.repo.latest_reading(self.dhaka.location_id)
        self.assertEqual(latest.aqi, 150)
        self.assertIsNone(latest.pm25)
        since = self.repo.readings_since(self.dhaka.location_id, now - timedelta(hours=1))
        self.assertEqual(len(since), 1)

    def test_no_reading_returns_none(self):
        self.assertIsNone(self.repo.latest_reading(self.dhaka.location_id))

    def test_diary_create_edit_delete(self):
        record = ExposureRecord(None, self.user.user_id, date(2026, 12, 15), 45, Activity.WORK, self.dhaka.location_id)
        saved = self.repo.add_exposure(record)
        self.assertIsNotNone(saved.record_id)
        saved.duration_minutes = 60
        self.assertTrue(self.repo.update_exposure(saved))
        self.assertEqual(self.repo.list_exposure(self.user.user_id)[0].duration_minutes, 60)
        self.assertTrue(self.repo.delete_exposure(self.user.user_id, saved.record_id))
        self.assertEqual(self.repo.list_exposure(self.user.user_id), [])

    def test_diary_rejects_invalid_duration(self):
        record = ExposureRecord(None, self.user.user_id, date(2026, 12, 15), 0, Activity.WORK, self.dhaka.location_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.add_exposure(record)

    def test_other_users_cannot_change_a_record(self):
        other = self.repo.add_user("Other", "other@example.com", "hash")
        saved = self.repo.add_exposure(
            ExposureRecord(None, self.user.user_id, date(2026, 12, 15), 30, Activity.TRAVEL, self.dhaka.location_id)
        )
        self.assertFalse(self.repo.delete_exposure(other.user_id, saved.record_id))

    def test_diary_date_filter(self):
        for day in (14, 15, 16):
            self.repo.add_exposure(
                ExposureRecord(None, self.user.user_id, date(2026, 12, day), 30, Activity.OTHER, self.dhaka.location_id)
            )
        found = self.repo.list_exposure(self.user.user_id, date(2026, 12, 15), date(2026, 12, 16))
        self.assertEqual(len(found), 2)

    def test_deleting_account_removes_personal_records(self):
        self.repo.set_profile(self.user.user_id, ProfileType.HEART)
        self.repo.save_location(self.user.user_id, self.dhaka.location_id)
        self.repo.add_exposure(
            ExposureRecord(None, self.user.user_id, date(2026, 12, 15), 30, Activity.WORK, self.dhaka.location_id)
        )
        self.repo.delete_user(self.user.user_id)
        self.assertIsNone(self.repo.get_user_by_email("test@example.com"))
        self.assertIsNone(self.repo.get_profile(self.user.user_id))
        self.assertEqual(self.repo.saved_locations(self.user.user_id), [])
        self.assertEqual(self.repo.list_exposure(self.user.user_id), [])


if __name__ == "__main__":
    unittest.main()
