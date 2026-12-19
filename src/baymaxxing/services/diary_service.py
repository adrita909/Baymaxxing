"""S3-08 exposure diary CRUD and S3-09 daily/weekly summaries.

FR-12/FR-13, NFR-04. Login and record ownership are enforced here in
the service. When a record has no AQI reference, the latest stored
reading for its location is used (AQI reference lookup); if there is
no stored reading the reference stays empty rather than being invented.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from ..data.repository import DatabaseRepository
from ..domain.models import Activity, ExposureRecord, User


class DiaryError(ValueError):
    """User-facing diary failure."""


def _require_user(user: User | None) -> User:
    if user is None or user.user_id is None:
        raise DiaryError("Please log in to use your exposure diary.")
    return user


def _valid_id(value) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool)
            and 0 < value <= 2**63 - 1)


def _coerce_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        value = value.date()
    elif isinstance(value, str):
        try:
            value = date.fromisoformat(value.strip())
        except ValueError:
            raise DiaryError("Please enter a valid date (YYYY-MM-DD).") from None
    if not isinstance(value, date):
        raise DiaryError("Please enter a valid date (YYYY-MM-DD).")
    if value > date.today():
        raise DiaryError("The date cannot be in the future.")
    return value


def _coerce_activity(value: Activity | str) -> Activity:
    if isinstance(value, Activity):
        return value
    try:
        return Activity(str(value).strip().lower())
    except ValueError:
        choices = ", ".join(activity.value for activity in Activity)
        raise DiaryError(f"Activity must be one of: {choices}.") from None


class ExposureDiaryService:
    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    # -- validation -----------------------------------------------------------
    def _validated(self, user: User, record: ExposureRecord) -> ExposureRecord:
        if record.user_id != user.user_id:
            raise DiaryError("You can only change your own diary records.")
        record.date = _coerce_date(record.date)
        if (
            isinstance(record.duration_minutes, bool)
            or not isinstance(record.duration_minutes, int)
            or not 1 <= record.duration_minutes <= 1440
        ):
            raise DiaryError("Duration must be between 1 and 1440 minutes.")
        record.activity = _coerce_activity(record.activity)
        if not _valid_id(record.location_id) or \
                self._repository.get_location(record.location_id) is None:
            raise DiaryError("Please choose a location from the list.")
        if record.aqi_ref is not None:
            if (
                isinstance(record.aqi_ref, bool)
                or not isinstance(record.aqi_ref, int)
                or not 0 <= record.aqi_ref <= 500
            ):
                raise DiaryError("AQI reference must be between 0 and 500.")
        else:
            latest = self._repository.latest_reading(record.location_id)
            if latest is not None and latest.aqi is not None \
                    and latest.aqi >= 0:
                # Auto-reference obeys the same 0-500 domain as manual.
                record.aqi_ref = min(latest.aqi, 500)
        return record

    # -- CRUD -------------------------------------------------------------------
    def add(self, user: User, record: ExposureRecord) -> ExposureRecord:
        _require_user(user)
        record = self._validated(user, record)
        record.record_id = None
        try:
            return self._repository.add_exposure(record)
        except Exception:
            raise DiaryError(
                "Please log in to use your exposure diary.") from None

    def update(self, user: User, record: ExposureRecord) -> ExposureRecord:
        _require_user(user)
        if not _valid_id(record.record_id):
            raise DiaryError("Choose a diary record to edit.")
        record = self._validated(user, record)
        if not self._repository.update_exposure(record):
            raise DiaryError("That diary record was not found.")
        return record

    def delete(self, user: User, record_id: int) -> None:
        _require_user(user)
        if not _valid_id(record_id) or \
                not self._repository.delete_exposure(user.user_id, record_id):
            raise DiaryError("That diary record was not found.")

    def list(
        self,
        user: User,
        start: date | None = None,
        end: date | None = None,
    ) -> list[ExposureRecord]:
        _require_user(user)
        # Parse-check bounds without the no-future rule: listing a
        # future range simply returns nothing.
        start = start.date() if isinstance(start, datetime) else start
        end = end.date() if isinstance(end, datetime) else end
        for bound in (start, end):
            if bound is not None and not isinstance(bound, date):
                raise DiaryError("Please enter a valid date (YYYY-MM-DD).")
        if start is not None and end is not None and start > end:
            raise DiaryError("The start date must be before the end date.")
        return self._repository.list_exposure(user.user_id, start, end)

    # -- S3-09 summaries ----------------------------------------------------------
    @staticmethod
    def _summarise(records: list[ExposureRecord]) -> dict:
        by_activity = {activity.value: 0 for activity in Activity}
        for record in records:
            by_activity[record.activity.value] += record.duration_minutes
        aqi_values = [r.aqi_ref for r in records if r.aqi_ref is not None]
        return {
            "entries": len(records),
            "total_minutes": sum(r.duration_minutes for r in records),
            "by_activity": by_activity,
            "aqi_entries": len(aqi_values),
            "average_aqi": (
                round(sum(aqi_values) / len(aqi_values), 1) if aqi_values else None
            ),
            "max_aqi": max(aqi_values) if aqi_values else None,
        }

    def daily_summary(self, user: User, day: date) -> dict:
        _require_user(user)
        day = _coerce_date(day)
        summary = self._summarise(self.list(user, day, day))
        return {"date": day.isoformat(), **summary}

    def weekly_summary(self, user: User, week_start: date) -> dict:
        """Seven days starting at week_start, with a per-day breakdown."""
        _require_user(user)
        week_start = _coerce_date(week_start)
        week_end = week_start + timedelta(days=6)
        records = self.list(user, week_start, week_end)
        per_day = []
        for offset in range(7):
            day = week_start + timedelta(days=offset)
            day_records = [r for r in records if r.date == day]
            per_day.append({"date": day.isoformat(), **self._summarise(day_records)})
        return {
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            **self._summarise(records),
            "per_day": per_day,
        }
