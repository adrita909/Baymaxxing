from __future__ import annotations

from ..data.repository import DatabaseRepository
from ..domain.models import User


class AuthService:

    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    def register(self, name: str, email: str, password: str) -> User:
        raise NotImplementedError

    def login(self, email: str, password: str) -> User:
        raise NotImplementedError

    def logout(self) -> None:
        raise NotImplementedError

    def delete_account(self, user: User) -> None:
        raise NotImplementedError
