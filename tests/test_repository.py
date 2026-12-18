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


class RepositoryConstraintTest(unittest.TestCase):
    """S4-03: FK/constraint/upsert behaviour the S1 tests did not cover."""

    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.dhaka = self.repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
        self.user = self.repo.add_user("Test", "test@example.com", "hash")

    def tearDown(self):
        self.repo.close()

    def test_foreign_keys_reject_orphan_personal_records(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.set_profile(999999, ProfileType.CHILD)
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.save_location(999999, self.dhaka.location_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.add_exposure(ExposureRecord(
                None, 999999, date(2026, 12, 15), 30, Activity.WORK,
                self.dhaka.location_id))

    def test_language_check_constraint(self):
        self.repo.set_language(self.user.user_id, "bn")
        self.assertEqual(
            self.repo.get_user_by_email("test@example.com").language, "bn")
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.set_language(self.user.user_id, "fr")

    def test_location_upsert_keeps_existing_coordinates(self):
        again = self.repo.add_location("Dhaka", "Dhaka")  # no coordinates
        self.assertEqual(again.location_id, self.dhaka.location_id)
        self.assertEqual(again.latitude, 23.81)
        moved = self.repo.add_location("Dhaka", "Dhaka", 23.9, 90.5)
        self.assertEqual(moved.latitude, 23.9)
        self.assertEqual(len(self.repo.list_locations()), 1)

    def test_reading_same_timestamp_replaces_not_duplicates(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        self.repo.save_reading(AQIRecord(self.dhaka.location_id, now, aqi=90))
        self.repo.save_reading(AQIRecord(self.dhaka.location_id, now, aqi=160))
        readings = self.repo.readings_since(
            self.dhaka.location_id, now - timedelta(hours=1))
        self.assertEqual(len(readings), 1)
        self.assertEqual(readings[0].aqi, 160)

    def test_threshold_seed_does_not_overwrite_edited_value(self):
        self.repo.seed_threshold(ProfileType.RESPIRATORY, 101)
        self.repo.set_threshold(ProfileType.RESPIRATORY, 80)
        self.repo.seed_threshold(ProfileType.RESPIRATORY, 101)
        self.assertEqual(self.repo.get_threshold(ProfileType.RESPIRATORY), 80)
        self.assertIsNone(self.repo.get_threshold(ProfileType.CHILD))

    def test_delete_missing_user_is_a_no_op(self):
        self.repo.delete_user(999999)  # must not raise
        self.assertIsNotNone(self.repo.get_user_by_email("test@example.com"))

    def test_update_exposure_for_other_user_returns_false(self):
        other = self.repo.add_user("Other", "other@example.com", "hash")
        saved = self.repo.add_exposure(ExposureRecord(
            None, self.user.user_id, date(2026, 12, 15), 30,
            Activity.WORK, self.dhaka.location_id))
        saved.user_id = other.user_id
        saved.duration_minutes = 999
        self.assertFalse(self.repo.update_exposure(saved))
        self.assertEqual(
            self.repo.list_exposure(self.user.user_id)[0].duration_minutes, 30)


if __name__ == "__main__":
    unittest.main()
