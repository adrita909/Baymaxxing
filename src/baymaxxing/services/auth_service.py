"""S2-06: registration, login and logout with salted password hashing.

Local accounts only (FR-10, NFR-05). Passwords are hashed with salted
``hashlib.scrypt`` (the decision recorded in docs/architecture.md) and the
plaintext password is never stored. All SQL stays in DatabaseRepository;
this service only validates input and manages the current session.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets

from ..data.repository import DatabaseRepository, DuplicateEmailError
from ..domain.models import User
from .admin_service import admin_emails_from_env

# Input-validation rules. Keep these in one place so the GUI messages and
# TC-08 / TC-09 / TC-16 all describe the same behaviour.
NAME_MAX_LENGTH = 100
PASSWORD_MIN_LENGTH = 8
_EMAIL_RE = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9._%+-]*[A-Za-z0-9])?"
    r"@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$")

# scrypt work factors (OWASP-recommended interactive-login parameters).
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64
_SALT_BYTES = 16


class AuthError(ValueError):
    """Validation/authentication failure with a user-facing message."""


def hash_password(password: str) -> str:
    """Return ``scrypt$n$r$p$salt_hex$hash_hex`` for a new random salt."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time check of a password against a stored scrypt hash."""
    try:
        algorithm, n, r, p, salt_hex, digest_hex = stored_hash.split("$")
        if algorithm != "scrypt":
            return False
        candidate = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(bytes.fromhex(digest_hex)),
        )
    except (ValueError, TypeError, OverflowError, AttributeError):
        return False
    return hmac.compare_digest(candidate.hex(), digest_hex)


def _clean_name(name: str) -> str:
    name = (name or "").strip()
    if not name:
        raise AuthError("Please enter your name.")
    if len(name) > NAME_MAX_LENGTH:
        raise AuthError(f"Name must be {NAME_MAX_LENGTH} characters or fewer.")
    return name


def _clean_email(email: str) -> str:
    email = (email or "").strip().lower()
    if ".." in email or not _EMAIL_RE.match(email) \
            or len(email.rsplit(".", 1)[-1]) < 2:
        raise AuthError("Please enter a valid email address.")
    return email


def _validate_password(password: str, confirm_password: str | None) -> None:
    if len(password or "") < PASSWORD_MIN_LENGTH:
        raise AuthError(
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
        )
    if not any(char.isalpha() for char in password) or not any(
        char.isdigit() for char in password
    ):
        raise AuthError("Password must contain at least one letter and one number.")
    if confirm_password is not None and password != confirm_password:
        raise AuthError("Passwords do not match.")


class AuthService:
    """Local accounts plus the in-memory session for the running app."""

    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository
        self._current_user: User | None = None

    @property
    def repository(self) -> DatabaseRepository:
        """Shared repository, so every service uses one database connection."""
        return self._repository

    @property
    def current_user(self) -> User | None:
        return self._current_user

    @property
    def is_logged_in(self) -> bool:
        return self._current_user is not None

    def register(
        self,
        name: str,
        email: str,
        password: str,
        confirm_password: str | None = None,
    ) -> User:
        """Create an account and log the new user in."""
        name = _clean_name(name)
        email = _clean_email(email)
        _validate_password(password, confirm_password)
        try:
            # OPT-01: an email listed in BAYMAXXING_ADMIN_EMAILS
            # registers with the admin role (see admin_service).
            role = "admin" if email in admin_emails_from_env() else "user"
            user = self._repository.add_user(
                name, email, hash_password(password), role=role)
        except DuplicateEmailError:
            raise AuthError(
                "An account with this email already exists. Please log in."
            ) from None
        self._current_user = user
        return user

    def login(self, email: str, password: str) -> User:
        email = (email or "").strip().lower()
        if not email or not password:
            raise AuthError("Please enter your email and password.")
        user = self._repository.get_user_by_email(email)
        # One message for both failures: never reveal whether the
        # email address is registered.
        if user is None or not verify_password(password, user.password_hash):
            raise AuthError("Incorrect email or password.")
        self._current_user = user
        return user

    def logout(self) -> None:
        self._current_user = None

    def delete_account(self, user: User, password: str) -> None:
        """S4-01: delete own account after password confirmation.

        Only the logged-in user can delete their own account, and only
        with their correct password; a wrong password deletes nothing.
        The repository delete cascades (SQLite foreign keys) to the
        health profile, diary entries and saved locations.
        """
        if (
            user is None
            or self._current_user is None
            or self._current_user.user_id != user.user_id
        ):
            raise AuthError("Please log in to delete your account.")
        stored = self._repository.get_user_by_email(user.email)
        if stored is None or stored.user_id != user.user_id:
            raise AuthError("Account not found.")
        if not password or not verify_password(password, stored.password_hash):
            raise AuthError(
                "Incorrect password. Your account has not been deleted."
            )
        self._repository.delete_user(user.user_id)
        self._current_user = None
