"""S3-01: historical AQI dataset cleaning, features and split."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.domain.models import AQIRecord
from baymaxxing.forecasting.dataset import (
    FEATURE_NAMES,
    build_dataset,
    clean_readings,
    collect_history,
    export_csv,
    summarise,
    train_test_split,
)

START = datetime(2026, 12, 1, tzinfo=timezone.utc)


def records(values, start=START):
    return [AQIRecord(1, start + timedelta(hours=i), aqi=v)
            for i, v in enumerate(values)]


def test_cleaning_drops_missing_invalid_and_duplicates():
    messy = records([100, None, 999, -5, 120])
    messy.append(AQIRecord(1, START, aqi=111))  # duplicate, last wins
    cleaned = clean_readings(messy)
    assert [aqi for _t, aqi in cleaned] == [111, 120]


def test_features_and_next_hour_target():
    dataset = build_dataset(records([100 + i for i in range(30)]))
    assert len(dataset) == 26
    assert dataset.feature_names == FEATURE_NAMES
    first = dataset.features[0]
    assert first[0] == 103 and first[1] == 102 and first[2] == 101
    assert dataset.targets[0] == 104


def test_gaps_do_not_become_fake_lags():
    hourly = records([100] * 10)
    gapped = hourly[:5] + records([100] * 5, START + timedelta(hours=20))
    dataset = build_dataset(gapped)
    # Only fully consecutive stretches produce samples.
    assert len(dataset) == 2


def test_chronological_split_no_shuffle():
    dataset = build_dataset(records([100 + i for i in range(54)]))
    train, test = train_test_split(dataset, test_ratio=0.2)
    assert len(train) + len(test) == len(dataset)
    assert train.timestamps[-1] < test.timestamps[0]


def test_collect_history_and_summary_and_csv(tmp_path):
    repo = DatabaseRepository(":memory:")
    repo.initialise_schema()
    location = repo.add_location("Dhaka", "Dhaka", 23.81, 90.41)
    for record in records([90 + i for i in range(30)],
                          datetime.now(timezone.utc) - timedelta(hours=29)):
        record.location_id = location.location_id
        repo.save_reading(record)
    history = collect_history(repo, location_id=location.location_id, days=7)
    dataset = build_dataset(history)
    summary = summarise(history, dataset)
    assert summary.readings_kept == 30
    assert summary.samples == len(dataset) > 0
    out = export_csv(dataset, tmp_path / "ml_dataset.csv")
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0].startswith("timestamp,lag_1h")
    assert len(lines) == len(dataset) + 1
