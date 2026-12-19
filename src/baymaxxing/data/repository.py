from __future__ import annotations

import sqlite3
import threading
from datetime import date, datetime, timezone
from pathlib import Path

from ..domain.models import (
    Activity,
    AQIRecord,
    ExposureRecord,
    HealthProfile,
    Location,
    ProfileType,
    User,
)

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


class DuplicateEmailError(Exception):
    pass


def _to_text(moment: datetime) -> str:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _to_user(row: sqlite3.Row) -> User:
    # OPT-01: role may be absent on a pre-migration row; default to user.
    role = row["role"] if "role" in row.keys() and row["role"] else "user"
    return User(row["user_id"], row["name"], row["email"],
                row["password_hash"], row["language"], role)


def _to_location(row: sqlite3.Row) -> Location:
    return Location(
        row["location_id"], row["name"], row["division"], row["latitude"], row["longitude"]
    )


def _to_reading(row: sqlite3.Row) -> AQIRecord:
    return AQIRecord(
        location_id=row["location_id"],
        time=datetime.fromisoformat(row["reading_time"]),
        aqi=row["aqi"],
        pm25=row["pm25"],
        pm10=row["pm10"],
        co=row["co"],
        no2=row["no2"],
        so2=row["so2"],
        o3=row["o3"],
    )


def _to_exposure(row: sqlite3.Row) -> ExposureRecord:
    return ExposureRecord(
        record_id=row["entry_id"],
        user_id=row["user_id"],
        date=date.fromisoformat(row["entry_date"]),
        duration_minutes=row["duration_minutes"],
        activity=Activity(row["activity"]),
        location_id=row["location_id"],
        aqi_ref=row["aqi_ref"],
    )


class DatabaseRepository:
    def __init__(self, db_path: str = "baymaxxing.db") -> None:
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._lock = threading.RLock()

    def initialise_schema(self) -> None:
        with self._lock:
            self._conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            # OPT-01 migration: databases created before the role column
            # existed get it added (existing users stay plain users).
            columns = {row[1] for row in
                       self._conn.execute("PRAGMA table_info(users)")}
            if "role" not in columns:
                self._conn.execute(
                    "ALTER TABLE users ADD COLUMN role TEXT NOT NULL "
                    "DEFAULT 'user' CHECK (role IN ('user', 'admin'))")
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cursor = self._conn.execute(sql, params)
            self._conn.commit()
            return cursor

    def _query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def add_user(self, name: str, email: str, password_hash: str,
                 language: str = "en", role: str = "user") -> User:
        email = email.strip().lower()
        try:
            cursor = self._execute(
                "INSERT INTO users (name, email, password_hash, language, role) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, email, password_hash, language, role),
            )
        except sqlite3.IntegrityError as error:
            if "users.email" in str(error) or "UNIQUE" in str(error):
                raise DuplicateEmailError(email) from error
            raise
        return User(cursor.lastrowid, name, email, password_hash, language, role)

    def set_user_role(self, email: str, role: str) -> bool:
        """OPT-01: grant/revoke admin by email; True if a user matched."""
        cursor = self._execute(
            "UPDATE users SET role = ? WHERE email = ?",
            (role, email.strip().lower()))
        return cursor.rowcount == 1

    def get_user_by_email(self, email: str) -> User | None:
        rows = self._query("SELECT * FROM users WHERE email = ?", (email.strip().lower(),))
        return _to_user(rows[0]) if rows else None

    def set_language(self, user_id: int, language: str) -> None:
        self._execute("UPDATE users SET language = ? WHERE user_id = ?", (language, user_id))

    def delete_user(self, user_id: int) -> None:
        self._execute("DELETE FROM users WHERE user_id = ?", (user_id,))

    def set_profile(self, user_id: int, profile_type: ProfileType) -> None:
        self._execute(
            "INSERT INTO health_profiles (user_id, profile_type) VALUES (?, ?) "
            "ON CONFLICT (user_id) DO UPDATE SET profile_type = excluded.profile_type",
            (user_id, profile_type.value),
        )

    def get_profile(self, user_id: int) -> HealthProfile | None:
        rows = self._query("SELECT * FROM health_profiles WHERE user_id = ?", (user_id,))
        if not rows:
            return None
        return HealthProfile(user_id, ProfileType(rows[0]["profile_type"]))

    def delete_profile(self, user_id: int) -> bool:
        """S2-07: the health profile is voluntary, so it can be removed."""
        cursor = self._execute(
            "DELETE FROM health_profiles WHERE user_id = ?", (user_id,)
        )
        return cursor.rowcount == 1

    def add_location(
        self,
        name: str,
        division: str,
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> Location:
        self._execute(
            "INSERT INTO locations (name, division, latitude, longitude) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (name, division) DO UPDATE SET "
            "latitude = COALESCE(excluded.latitude, locations.latitude), "
            "longitude = COALESCE(excluded.longitude, locations.longitude)",
            (name, division, latitude, longitude),
        )
        rows = self._query("SELECT * FROM locations WHERE name = ? AND division = ?", (name, division))
        return _to_location(rows[0])

    def list_locations(self) -> list[Location]:
        rows = self._query("SELECT * FROM locations ORDER BY division, name")
        return [_to_location(row) for row in rows]

    def get_location(self, location_id: int) -> Location | None:
        rows = self._query(
            "SELECT * FROM locations WHERE location_id = ?", (location_id,)
        )
        return _to_location(rows[0]) if rows else None

    def locations_by_division(self) -> dict[str, list[Location]]:
        grouped: dict[str, list[Location]] = {}
        for location in self.list_locations():
            grouped.setdefault(location.division, []).append(location)
        return grouped

    def save_location(self, user_id: int, location_id: int) -> None:
        self._execute(
            "INSERT OR IGNORE INTO saved_locations (user_id, location_id) VALUES (?, ?)",
            (user_id, location_id),
        )

    def unsave_location(self, user_id: int, location_id: int) -> None:
        self._execute(
            "DELETE FROM saved_locations WHERE user_id = ? AND location_id = ?",
            (user_id, location_id),
        )

    def saved_locations(self, user_id: int) -> list[Location]:
        rows = self._query(
            "SELECT l.* FROM locations l JOIN saved_locations s ON s.location_id = l.location_id "
            "WHERE s.user_id = ? ORDER BY s.rowid DESC",  # most recently saved = preferred
            (user_id,),
        )
        return [_to_location(row) for row in rows]

    # -- S3-06: per-profile warning thresholds --------------------------------
    def seed_threshold(self, profile_type: ProfileType, warning_aqi: int) -> None:
        """Insert a default threshold without overwriting an edited one."""
        self._execute(
            "INSERT OR IGNORE INTO thresholds (profile_type, warning_aqi) VALUES (?, ?)",
            (profile_type.value, warning_aqi),
        )

    def set_threshold(self, profile_type: ProfileType, warning_aqi: int) -> None:
        if (isinstance(warning_aqi, bool)
                or not isinstance(warning_aqi, int)
                or not 0 <= warning_aqi <= 500):
            raise ValueError("warning_aqi must be an int between 0 and 500")
        self._execute(
            "INSERT INTO thresholds (profile_type, warning_aqi) VALUES (?, ?) "
            "ON CONFLICT (profile_type) DO UPDATE SET "
            "warning_aqi = excluded.warning_aqi",
            (profile_type.value, warning_aqi),
        )

    def get_threshold(self, profile_type: ProfileType) -> int | None:
        rows = self._query(
            "SELECT warning_aqi FROM thresholds WHERE profile_type = ?",
            (profile_type.value,),
        )
        if not rows:
            return None
        value = rows[0]["warning_aqi"]
        return value if isinstance(value, int) and 0 <= value <= 500 else None

    # -- OPT-01: editable advice rules ---------------------------------------
    def seed_advice_rule(self, aqi_category: str, profile_type: ProfileType,
                         message_en: str, message_bn: str) -> None:
        """Insert a default rule without overwriting an admin edit."""
        self._execute(
            "INSERT OR IGNORE INTO advice_rules "
            "(aqi_category, profile_type, message_en, message_bn) "
            "VALUES (?, ?, ?, ?)",
            (aqi_category, profile_type.value, message_en, message_bn))

    def set_advice_rule(self, aqi_category: str, profile_type: ProfileType,
                        message_en: str, message_bn: str) -> None:
        self._execute(
            "INSERT INTO advice_rules "
            "(aqi_category, profile_type, message_en, message_bn) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (aqi_category, profile_type) "
            "DO UPDATE SET message_en = excluded.message_en, "
            "message_bn = excluded.message_bn",
            (aqi_category, profile_type.value, message_en, message_bn))

    def get_advice_rule(self, aqi_category: str,
                        profile_type: ProfileType) -> tuple[str, str] | None:
        rows = self._query(
            "SELECT message_en, message_bn FROM advice_rules "
            "WHERE aqi_category = ? AND profile_type = ?",
            (aqi_category, profile_type.value))
        if not rows:
            return None
        return rows[0]["message_en"], rows[0]["message_bn"]

    def list_advice_rules(self) -> list[tuple[str, str, str, str]]:
        rows = self._query(
            "SELECT aqi_category, profile_type, message_en, message_bn "
            "FROM advice_rules ORDER BY aqi_category, profile_type")
        return [(r["aqi_category"], r["profile_type"],
                 r["message_en"], r["message_bn"]) for r in rows]

    def clear_advice_rules(self) -> None:
        self._execute("DELETE FROM advice_rules")

    def save_reading(self, record: AQIRecord) -> None:
        self._execute(
            "INSERT OR REPLACE INTO aqi_readings "
            "(location_id, reading_time, aqi, pm25, pm10, co, no2, so2, o3) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                record.location_id,
                _to_text(record.time),
                record.aqi,
                record.pm25,
                record.pm10,
                record.co,
                record.no2,
                record.so2,
                record.o3,
            ),
        )

    def latest_reading(self, location_id: int) -> AQIRecord | None:
        rows = self._query(
            "SELECT * FROM aqi_readings WHERE location_id = ? ORDER BY reading_time DESC LIMIT 1",
            (location_id,),
        )
        return _to_reading(rows[0]) if rows else None

    def readings_since(self, location_id: int, since: datetime) -> list[AQIRecord]:
        rows = self._query(
            "SELECT * FROM aqi_readings WHERE location_id = ? AND reading_time >= ? "
            "ORDER BY reading_time",
            (location_id, _to_text(since)),
        )
        return [_to_reading(row) for row in rows]

    def add_exposure(self, record: ExposureRecord) -> ExposureRecord:
        cursor = self._execute(
            "INSERT INTO diary_entries "
            "(user_id, entry_date, duration_minutes, activity, location_id, aqi_ref) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                record.user_id,
                record.date.isoformat(),
                record.duration_minutes,
                record.activity.value,
                record.location_id,
                record.aqi_ref,
            ),
        )
        record.record_id = cursor.lastrowid
        return record

    def update_exposure(self, record: ExposureRecord) -> bool:
        cursor = self._execute(
            "UPDATE diary_entries SET entry_date = ?, duration_minutes = ?, activity = ?, "
            "location_id = ?, aqi_ref = ? WHERE entry_id = ? AND user_id = ?",
            (
                record.date.isoformat(),
                record.duration_minutes,
                record.activity.value,
                record.location_id,
                record.aqi_ref,
                record.record_id,
                record.user_id,
            ),
        )
        return cursor.rowcount == 1

    def delete_exposure(self, user_id: int, record_id: int) -> bool:
        cursor = self._execute(
            "DELETE FROM diary_entries WHERE entry_id = ? AND user_id = ?",
            (record_id, user_id),
        )
        return cursor.rowcount == 1

    def list_exposure(
        self, user_id: int, start: date | None = None, end: date | None = None
    ) -> list[ExposureRecord]:
        sql = "SELECT * FROM diary_entries WHERE user_id = ?"
        params: list = [user_id]
        if start is not None:
            sql += " AND entry_date >= ?"
            params.append(start.isoformat())
        if end is not None:
            sql += " AND entry_date <= ?"
            params.append(end.isoformat())
        sql += " ORDER BY entry_date DESC, entry_id DESC"
        return [_to_exposure(row) for row in self._query(sql, tuple(params))]
