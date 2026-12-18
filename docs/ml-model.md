# ML forecast model (S3-02)

## Model

`MLForecastStrategy` in `src/baymaxxing/forecasting/ml.py` trains a
scikit-learn `HistGradientBoostingRegressor` (200 trees, learning
rate 0.06, max depth 3, fixed random seed) on the S3-01 dataset for
the selected location: lag/rolling AQI features plus hour and
weekday, predicting the next hour's AQI. The 24-hour forecast applies
the one-hour model repeatedly, feeding each prediction back into the
lag features, and clips values to the valid 0-500 AQI range. The
forecast method label shown to the user is `ml`.

The strategy needs at least 50 training samples from the location's
stored history and scikit-learn installed; otherwise it reports
itself unavailable and the S3-03 selector falls back to the provider
or statistical method.

## Validation and metrics

`evaluate(records)` trains on the earliest 80% of the dataset and
scores the held-out latest 20% (chronological split, no shuffling).
It records:

- model MAE and RMSE on the held-out test split;
- persistence-baseline MAE and RMSE (next hour = current hour) on the
  same split, so the model is always compared with a naive baseline;
- sample counts used.

Metrics must be quoted from this held-out evaluation for the actual
location history, never from training data. On short or sparse
history the model can be worse than persistence; in that case the
numbers say so and accuracy must not be overstated.

## Limitations

- Trained per location on stored history only; sparse history means a
  weak model (see `docs/ml-dataset.md`).
- Recursive one-hour prediction accumulates error over 24 hours, so
  later hours are less reliable than the first few.
- No weather inputs (wind, rain, temperature) are used yet, so sudden
  changes driven by weather will be missed.
- Provider AQI is modelled data, so the model learns provider
  behaviour, not ground-sensor truth.
