from __future__ import annotations


class DatabaseRepository:

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path

    def initialise_schema(self) -> None:
        raise NotImplementedError
