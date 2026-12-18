"""S2-07 profile management tests."""
import tempfile
import unittest
from pathlib import Path

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import ProfileType
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.profile_service import ProfileError, ProfileService


class ProfileServiceTest(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.auth = AuthService(self.repo)
        self.user = self.auth.register("Rawnak", "r@example.com", "passw0rd", "passw0rd")
        self.profiles = ProfileService(self.repo)

    def tearDown(self):
        self.repo.close()

    def test_profile_is_optional_and_defaults_to_general(self):
        self.assertIsNone(self.profiles.get_profile(self.user))
        self.assertEqual(self.profiles.profile_type_for(self.user), ProfileType.GENERAL)
        self.assertEqual(self.profiles.profile_type_for(None), ProfileType.GENERAL)

    def test_set_change_and_delete_all_seven_profiles(self):
        self.assertEqual(len(ProfileType), 7)
        for profile_type in ProfileType:
            saved = self.profiles.set_profile(self.user, profile_type)
            self.assertEqual(saved.profile_type, profile_type)
            self.assertEqual(
                self.profiles.get_profile(self.user).profile_type, profile_type
            )
        self.assertTrue(self.profiles.delete_profile(self.user))
        self.assertIsNone(self.profiles.get_profile(self.user))
        self.assertFalse(self.profiles.delete_profile(self.user))

    def test_profile_survives_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "app.db"
            repo = DatabaseRepository(str(db))
            repo.initialise_schema()
            auth = AuthService(repo)
            user = auth.register("A", "a@example.com", "passw0rd", "passw0rd")
            ProfileService(repo).set_profile(user, ProfileType.RESPIRATORY)
            repo.close()

            repo2 = DatabaseRepository(str(db))
            repo2.initialise_schema()
            user2 = AuthService(repo2).login("a@example.com", "passw0rd")
            profile = ProfileService(repo2).get_profile(user2)
            self.assertEqual(profile.profile_type, ProfileType.RESPIRATORY)
            repo2.close()

    def test_login_required_and_invalid_profile_rejected(self):
        with self.assertRaises(ProfileError):
            self.profiles.get_profile(None)
        with self.assertRaises(ProfileError):
            self.profiles.set_profile(None, ProfileType.CHILD)
        with self.assertRaises(ProfileError):
            self.profiles.set_profile(self.user, "not-a-profile")
        # String values from the database/UI are accepted.
        self.profiles.set_profile(self.user, "elderly")
        self.assertEqual(
            self.profiles.get_profile(self.user).profile_type, ProfileType.ELDERLY
        )


class ProfileIsolationTest(unittest.TestCase):
    """S4-03: one user's profile never leaks into another's."""

    def test_profiles_are_isolated_between_users(self):
        repo = DatabaseRepository(":memory:")
        repo.initialise_schema()
        auth = AuthService(repo)
        first = auth.register("A", "a@example.com", "passw0rd", "passw0rd")
        second = auth.register("B", "b@example.com", "passw0rd", "passw0rd")
        profiles = ProfileService(repo)
        profiles.set_profile(first, ProfileType.CHILD)
        self.assertIsNone(profiles.get_profile(second))
        self.assertEqual(profiles.profile_type_for(second), ProfileType.GENERAL)
        profiles.set_profile(second, ProfileType.HEART)
        profiles.delete_profile(first)
        self.assertIsNone(profiles.get_profile(first))
        self.assertEqual(
            profiles.get_profile(second).profile_type, ProfileType.HEART)
        repo.close()


if __name__ == "__main__":
    unittest.main()
