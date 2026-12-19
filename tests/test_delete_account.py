"""S4-01: delete account and personal records, password-confirmed."""
import unittest
from datetime import date

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import Activity, ExposureRecord, ProfileType
from baymaxxing.services.auth_service import AuthError, AuthService
from baymaxxing.services.location_service import LocationService


class DeleteAccountTest(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.auth = AuthService(self.repo)
        locations = LocationService(self.repo)
        locations.seed_predefined()
        self.dhaka = locations.by_division()["Dhaka"][0]
        self.user = self.auth.register(
            "Rawnak", "r@example.com", "passw0rd", "passw0rd")
        self._add_personal_records(self.user)

    def tearDown(self):
        self.repo.close()

    def _add_personal_records(self, user):
        self.repo.set_profile(user.user_id, ProfileType.RESPIRATORY)
        self.repo.save_location(user.user_id, self.dhaka.location_id)
        self.repo.add_exposure(ExposureRecord(
            None, user.user_id, date.today(), 45, Activity.WORK,
            self.dhaka.location_id, 150))

    def _personal_records(self, user):
        return (
            self.repo.get_user_by_email(user.email),
            self.repo.get_profile(user.user_id),
            self.repo.saved_locations(user.user_id),
            self.repo.list_exposure(user.user_id),
        )

    def test_correct_password_deletes_everything_and_logs_out(self):
        self.auth.delete_account(self.user, "passw0rd")
        self.assertFalse(self.auth.is_logged_in)
        self.assertIsNone(self.auth.current_user)
        account, profile, saved, diary = self._personal_records(self.user)
        self.assertIsNone(account)
        self.assertIsNone(profile)
        self.assertEqual(saved, [])
        self.assertEqual(diary, [])
        # The deleted credentials no longer log in.
        with self.assertRaises(AuthError):
            self.auth.login("r@example.com", "passw0rd")

    def test_wrong_password_deletes_nothing(self):
        for password in ("wrong123", "", None):
            with self.subTest(password=password):
                with self.assertRaisesRegex(AuthError, "not been deleted"):
                    self.auth.delete_account(self.user, password)
        self.assertTrue(self.auth.is_logged_in)
        account, profile, saved, diary = self._personal_records(self.user)
        self.assertIsNotNone(account)
        self.assertIsNotNone(profile)
        self.assertEqual(len(saved), 1)
        self.assertEqual(len(diary), 1)

    def test_guest_and_other_users_cannot_delete(self):
        other = self.auth.register(
            "Other", "o@example.com", "passw0rd", "passw0rd")
        # Logged in as Other: cannot delete Rawnak's account, even
        # with Rawnak's correct password.
        with self.assertRaises(AuthError):
            self.auth.delete_account(self.user, "passw0rd")
        self.auth.logout()
        with self.assertRaises(AuthError):
            self.auth.delete_account(other, "passw0rd")
        self.assertIsNotNone(self.repo.get_user_by_email("r@example.com"))
        self.assertIsNotNone(self.repo.get_user_by_email("o@example.com"))

    def test_other_users_data_untouched(self):
        other = self.auth.register(
            "Other", "o@example.com", "passw0rd", "passw0rd")
        self._add_personal_records(other)
        self.auth.login("r@example.com", "passw0rd")
        self.auth.delete_account(self.user, "passw0rd")
        account, profile, saved, diary = self._personal_records(other)
        self.assertIsNotNone(account)
        self.assertIsNotNone(profile)
        self.assertEqual(len(saved), 1)
        self.assertEqual(len(diary), 1)
        # Shared public data (locations) also survives.
        self.assertIsNotNone(self.repo.get_location(self.dhaka.location_id))

    def test_email_can_be_reused_after_deletion(self):
        self.auth.delete_account(self.user, "passw0rd")
        fresh = self.auth.register(
            "Rawnak Again", "r@example.com", "newpass1", "newpass1")
        self.assertNotEqual(fresh.user_id, self.user.user_id)
        # A fresh account starts with no personal records.
        self.assertIsNone(self.repo.get_profile(fresh.user_id))
        self.assertEqual(self.repo.list_exposure(fresh.user_id), [])


if __name__ == "__main__":
    unittest.main()
