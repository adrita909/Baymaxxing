"""S3-08 diary CRUD and S3-09 daily/weekly summary tests."""
import unittest
from datetime import date, datetime, timedelta, timezone

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import AQIRecord, Activity, ExposureRecord
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.diary_service import DiaryError, ExposureDiaryService
from baymaxxing.services.location_service import LocationService

TODAY = date.today()


class DiaryServiceTest(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.auth = AuthService(self.repo)
        self.user = self.auth.register("Rawnak", "r@example.com", "passw0rd", "passw0rd")
        self.other = self.auth.register("Other", "o@example.com", "passw0rd", "passw0rd")
        locations = LocationService(self.repo)
        locations.seed_predefined()
        self.dhaka = locations.by_division()["Dhaka"][0]
        self.diary = ExposureDiaryService(self.repo)

    def tearDown(self):
        self.repo.close()

    def record(self, **overrides):
        values = dict(
            record_id=None,
            user_id=self.user.user_id,
            date=TODAY,
            duration_minutes=60,
            activity=Activity.WORK,
            location_id=self.dhaka.location_id,
            aqi_ref=150,
        )
        values.update(overrides)
        return ExposureRecord(**values)

    def test_add_list_update_delete(self):
        saved = self.diary.add(self.user, self.record())
        self.assertIsNotNone(saved.record_id)
        self.assertEqual(len(self.diary.list(self.user)), 1)

        saved.duration_minutes = 90
        saved.activity = Activity.TRAVEL
        self.diary.update(self.user, saved)
        listed = self.diary.list(self.user)[0]
        self.assertEqual(listed.duration_minutes, 90)
        self.assertEqual(listed.activity, Activity.TRAVEL)

        self.diary.delete(self.user, saved.record_id)
        self.assertEqual(self.diary.list(self.user), [])
        with self.assertRaises(DiaryError):
            self.diary.delete(self.user, saved.record_id)

    def test_validation_rejects_invalid_input(self):
        bad_records = [
            self.record(duration_minutes=0),
            self.record(duration_minutes=1441),
            self.record(date=TODAY + timedelta(days=1)),
            self.record(activity="sleeping"),
            self.record(location_id=999999),
            self.record(aqi_ref=501),
            self.record(aqi_ref=-5),
        ]
        for record in bad_records:
            with self.subTest(record=record):
                with self.assertRaises(DiaryError):
                    self.diary.add(self.user, record)
        self.assertEqual(self.diary.list(self.user), [])

    def test_ownership_and_login_enforced(self):
        saved = self.diary.add(self.user, self.record())
        with self.assertRaises(DiaryError):
            self.diary.delete(self.other, saved.record_id)
        stolen = self.record(record_id=saved.record_id, user_id=self.other.user_id)
        with self.assertRaises(DiaryError):
            self.diary.update(self.other, stolen)
        with self.assertRaises(DiaryError):
            self.diary.list(None)
        self.assertEqual(len(self.diary.list(self.user)), 1)

    def test_aqi_reference_lookup_from_latest_reading(self):
        self.repo.save_reading(AQIRecord(
            location_id=self.dhaka.location_id,
            time=datetime.now(timezone.utc),
            aqi=175,
        ))
        saved = self.diary.add(self.user, self.record(aqi_ref=None))
        self.assertEqual(saved.aqi_ref, 175)

    def test_daily_and_weekly_summaries(self):
        monday = TODAY - timedelta(days=6)
        self.diary.add(self.user, self.record(
            date=monday, duration_minutes=30, activity=Activity.WORK, aqi_ref=100))
        self.diary.add(self.user, self.record(
            date=TODAY, duration_minutes=60, activity=Activity.WORK, aqi_ref=150))
        self.diary.add(self.user, self.record(
            date=TODAY, duration_minutes=30, activity=Activity.RECREATION, aqi_ref=None))

        daily = self.diary.daily_summary(self.user, TODAY)
        self.assertEqual(daily["entries"], 2)
        self.assertEqual(daily["total_minutes"], 90)
        self.assertEqual(daily["by_activity"]["work"], 60)
        self.assertEqual(daily["average_aqi"], 150.0)
        self.assertEqual(daily["max_aqi"], 150)

        weekly = self.diary.weekly_summary(self.user, monday)
        self.assertEqual(weekly["entries"], 3)
        self.assertEqual(weekly["total_minutes"], 120)
        self.assertEqual(len(weekly["per_day"]), 7)
        self.assertEqual(weekly["per_day"][0]["total_minutes"], 30)
        self.assertEqual(weekly["per_day"][-1]["total_minutes"], 90)
        self.assertEqual(weekly["average_aqi"], 125.0)

        with self.assertRaises(DiaryError):
            self.diary.weekly_summary(None, monday)
        empty = self.diary.daily_summary(self.other, TODAY)
        self.assertEqual(empty["entries"], 0)
        self.assertIsNone(empty["average_aqi"])


class DiaryBoundaryTest(unittest.TestCase):
    """S4-03: duration boundaries and summary window edges."""

    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.auth = AuthService(self.repo)
        self.user = self.auth.register(
            "Rawnak", "r@example.com", "passw0rd", "passw0rd")
        locations = LocationService(self.repo)
        locations.seed_predefined()
        self.dhaka = locations.by_division()["Dhaka"][0]
        self.diary = ExposureDiaryService(self.repo)

    def tearDown(self):
        self.repo.close()

    def record(self, **overrides):
        values = dict(record_id=None, user_id=self.user.user_id, date=TODAY,
                      duration_minutes=60, activity=Activity.WORK,
                      location_id=self.dhaka.location_id, aqi_ref=100)
        values.update(overrides)
        return ExposureRecord(**values)

    def test_duration_boundaries_accepted(self):
        self.diary.add(self.user, self.record(duration_minutes=1))
        self.diary.add(self.user, self.record(duration_minutes=1440))
        self.assertEqual(len(self.diary.list(self.user)), 2)

    def test_weekly_summary_excludes_day_eight(self):
        start = TODAY - timedelta(days=6)
        self.diary.add(self.user, self.record(
            date=start - timedelta(days=1), duration_minutes=500))
        self.diary.add(self.user, self.record(date=start, duration_minutes=30))
        self.diary.add(self.user, self.record(date=TODAY, duration_minutes=60))
        weekly = self.diary.weekly_summary(self.user, start)
        self.assertEqual(weekly["entries"], 2)
        self.assertEqual(weekly["total_minutes"], 90)

    def test_list_is_newest_first(self):
        self.diary.add(self.user, self.record(date=TODAY - timedelta(days=2)))
        self.diary.add(self.user, self.record(date=TODAY))
        dates = [r.date for r in self.diary.list(self.user)]
        self.assertEqual(dates, sorted(dates, reverse=True))


if __name__ == "__main__":
    unittest.main()
