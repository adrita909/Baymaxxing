"""S3-01: collect historical AQI data and prepare the ML dataset.

Historical readings are the hourly AQI records the app already stores
in SQLite (``aqi_readings``, originally from the Open-Meteo provider).
This module turns them into a clean, supervised dataset for the S3-02
forecast model:

- cleaning: sort by time, drop duplicate timestamps (keep the last),
  drop missing or out-of-range AQI values (valid range 0-500);
- features: previous 1/2/3-hour AQI lags, 3-hour and 24-hour rolling
  means, hour of day and weekday, with the next hour's AQI as target;
  a sample is only built when the lag hours are truly consecutive, so
  gaps in the history never become fake lag values;
- split: chronological train/test split (no shuffling, because this is
  time-series data and shuffling would leak the future into training).

Limitations are documented in docs/ml-dataset.md. In short: the
history only covers locations/times the app has fetched, provider AQI
is modelled rather than measured by a local sensor, and short history
means weak seasonal coverage, so accuracy must not be overstated.
"""
from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..data.repository import DatabaseRepository
from ..domain.models import AQIRecord

FEATURE_NAMES = (
    "lag_1h", "lag_2h", "lag_3h",
    "rolling_mean_3h", "rolling_mean_24h",
    "hour_sin", "hour_cos", "weekday",
)
MIN_AQI, MAX_AQI = 0, 500


@dataclass(frozen=True)
class Dataset:
    """Supervised samples: X rows, y targets, with their timestamps."""
    features: list[list[float]]
    targets: list[float]
    timestamps: list[datetime]
    feature_names: tuple[str, ...] = FEATURE_NAMES

    def __len__(self) -> int:
        return len(self.targets)


@dataclass(frozen=True)
class DatasetSummary:
    readings_in: int
    readings_kept: int
    samples: int
    start: datetime | None
    end: datetime | None

    @property
    def dropped(self) -> int:
        return self.readings_in - self.readings_kept


def _utc(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def clean_readings(records: list[AQIRecord]) -> list[tuple[datetime, int]]:
    """Sort, de-duplicate and drop missing/out-of-range AQI readings."""
    by_time: dict[datetime, int] = {}
    for record in records:
        if record.aqi is None or not MIN_AQI <= record.aqi <= MAX_AQI:
            continue
        by_time[_utc(record.time)] = int(record.aqi)  # last one wins
    return sorted(by_time.items())


def build_dataset(records: list[AQIRecord]) -> Dataset:
    """Build lag/rolling features with the next hour's AQI as target."""
    cleaned = clean_readings(records)
    features: list[list[float]] = []
    targets: list[float] = []
    timestamps: list[datetime] = []
    values = [aqi for _time, aqi in cleaned]
    for index in range(3, len(cleaned) - 1):
        moment = cleaned[index][0]
        # Lags must be truly consecutive hours, and so must the target.
        expected = [moment - timedelta(hours=h) for h in (3, 2, 1)]
        actual = [cleaned[index - h][0] for h in (3, 2, 1)]
        if actual != expected:
            continue
        if cleaned[index + 1][0] != moment + timedelta(hours=1):
            continue
        window_24 = values[max(0, index - 23):index + 1]
        angle = 2 * math.pi * moment.hour / 24
        features.append([
            float(values[index]),            # lag_1h (current hour)
            float(values[index - 1]),        # lag_2h
            float(values[index - 2]),        # lag_3h
            sum(values[index - 2:index + 1]) / 3,
            sum(window_24) / len(window_24),
            math.sin(angle),
            math.cos(angle),
            float(moment.weekday()),
        ])
        targets.append(float(values[index + 1]))
        timestamps.append(moment)
    return Dataset(features, targets, timestamps)


def train_test_split(
    dataset: Dataset, test_ratio: float = 0.2,
) -> tuple[Dataset, Dataset]:
    """Chronological split: earliest samples train, latest ones test."""
    if not 0 < test_ratio < 1:
        raise ValueError("test_ratio must be between 0 and 1")
    cut = int(len(dataset) * (1 - test_ratio))
    if len(dataset) >= 2:
        cut = min(max(cut, 1), len(dataset) - 1)
    train = Dataset(dataset.features[:cut], dataset.targets[:cut],
                    dataset.timestamps[:cut], dataset.feature_names)
    test = Dataset(dataset.features[cut:], dataset.targets[cut:],
                   dataset.timestamps[cut:], dataset.feature_names)
    return train, test


def collect_history(
    repository: DatabaseRepository,
    location_id: int,
    days: int = 90,
    now: datetime | None = None,
) -> list[AQIRecord]:
    """Historical readings for one location from the app database."""
    now = _utc(now or datetime.now(timezone.utc))
    return repository.readings_since(location_id, now - timedelta(days=days))


def summarise(records: list[AQIRecord], dataset: Dataset) -> DatasetSummary:
    cleaned = clean_readings(records)
    return DatasetSummary(
        readings_in=len(records),
        readings_kept=len(cleaned),
        samples=len(dataset),
        start=cleaned[0][0] if cleaned else None,
        end=cleaned[-1][0] if cleaned else None,
    )


def export_csv(dataset: Dataset, path: str | Path) -> Path:
    """Write the dataset as CSV (timestamp, features..., target_aqi)."""
    path = Path(path)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["timestamp", *dataset.feature_names, "target_aqi"])
        for moment, row, target in zip(
                dataset.timestamps, dataset.features, dataset.targets):
            writer.writerow([moment.isoformat(), *row, target])
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the S3-01 ML dataset from stored AQI history.")
    parser.add_argument("--db", required=True, help="SQLite database path")
    parser.add_argument("--location-id", type=int, required=True)
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--out", default="ml_dataset.csv")
    args = parser.parse_args(argv)
    repository = DatabaseRepository(args.db)
    records = collect_history(repository, args.location_id, days=args.days)
    dataset = build_dataset(records)
    summary = summarise(records, dataset)
    export_csv(dataset, args.out)
    print(f"readings: {summary.readings_in} in, {summary.readings_kept} kept, "
          f"{summary.dropped} dropped; samples: {summary.samples}; "
          f"range: {summary.start} to {summary.end}; wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
