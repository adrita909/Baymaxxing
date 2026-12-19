"""S2-06: registration, login, logout, salted hashing (TC-08/09/16)."""
import unittest

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.services.auth_service import AuthError, AuthService, verify_password


class AuthServiceTest(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.auth = AuthService(self.repo)

    def tearDown(self):
        self.repo.close()

    def register(self, email="rawnak@example.com", password="passw0rd"):
        return self.auth.register("Rawnak", email, password, password)

    def test_register_logs_the_new_user_in(self):
        user = self.register()
        self.assertTrue(self.auth.is_logged_in)
        self.assertEqual(self.auth.current_user.user_id, user.user_id)
        self.assertEqual(user.email, "rawnak@example.com")

    def test_login_and_logout(self):
        self.register()
        self.auth.logout()
        self.assertFalse(self.auth.is_logged_in)
        # Email matching is case-insensitive, as in the repository.
        user = self.auth.login("RAWNAK@example.com", "passw0rd")
        self.assertEqual(user.name, "Rawnak")
        self.auth.logout()
        self.assertIsNone(self.auth.current_user)

    def test_password_is_salted_scrypt_never_plaintext(self):
        self.register()
        other = self.auth.register("Other", "other@example.com", "passw0rd", "passw0rd")
        stored = self.repo.get_user_by_email("rawnak@example.com").password_hash
        self.assertTrue(stored.startswith("scrypt$"))
        self.assertNotIn("passw0rd", stored)
        # Same password, different salt -> different stored hash.
        self.assertNotEqual(stored, other.password_hash)

    def test_duplicate_email_is_a_clear_error(self):
        self.register()
        with self.assertRaisesRegex(AuthError, "already exists"):
            self.register(email="RAWNAK@example.com")

    def test_registration_validation(self):
        cases = [
            ("", "a@example.com", "passw0rd", "passw0rd"),          # no name
            ("Name", "not-an-email", "passw0rd", "passw0rd"),       # bad email
            ("Name", "a@example.com", "short1", "short1"),           # too short
            ("Name", "a@example.com", "onlyletters", "onlyletters"), # no number
            ("Name", "a@example.com", "passw0rd", "different1"),     # mismatch
        ]
        for name, email, password, confirm in cases:
            with self.subTest(email=email, password=password):
                with self.assertRaises(AuthError):
                    self.auth.register(name, email, password, confirm)
        self.assertFalse(self.auth.is_logged_in)

    def test_login_errors_do_not_reveal_whether_email_exists(self):
        self.register()
        self.auth.logout()
        with self.assertRaisesRegex(AuthError, "Incorrect email or password"):
            self.auth.login("rawnak@example.com", "wrong123")
        with self.assertRaisesRegex(AuthError, "Incorrect email or password"):
            self.auth.login("nobody@example.com", "passw0rd")
        with self.assertRaises(AuthError):
            self.auth.login("", "")
        self.assertFalse(self.auth.is_logged_in)

    def test_delete_account_clears_the_session(self):
        user = self.register()
        self.auth.delete_account(user, "passw0rd")
        self.assertFalse(self.auth.is_logged_in)
        self.assertIsNone(self.repo.get_user_by_email(user.email))



class AuthEdgeCaseTest(unittest.TestCase):
    """S4-03: gaps not covered by the S2-06 tests above."""

    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.auth = AuthService(self.repo)

    def tearDown(self):
        self.repo.close()

    def test_malformed_stored_hash_never_verifies(self):
        for stored in ("", "plaintext", "scrypt$bad", "bcrypt$1$2$3$aa$bb",
                       "scrypt$16384$8$1$zz$yy", None):
            with self.subTest(stored=stored):
                self.assertFalse(verify_password("passw0rd", stored))

    def test_name_and_email_are_normalised(self):
        user = self.auth.register(
            "  Rawnak  ", "  Rawnak@Example.COM ", "passw0rd", "passw0rd")
        self.assertEqual(user.name, "Rawnak")
        self.assertEqual(user.email, "rawnak@example.com")

    def test_minimum_length_password_boundary(self):
        # Exactly 8 chars with a letter and a number is accepted...
        self.auth.register("A", "a@example.com", "abcdefg1", "abcdefg1")
        self.assertTrue(self.auth.is_logged_in)
        # ...7 chars is not, even with letter+number.
        with self.assertRaises(AuthError):
            self.auth.register("B", "b@example.com", "abcde12", "abcde12")


if __name__ == "__main__":
    unittest.main()
