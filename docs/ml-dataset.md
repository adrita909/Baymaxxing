# ML dataset (S3-01)

## Source

Historical hourly AQI readings already stored by the app in SQLite
(`aqi_readings`), originally fetched from the Open-Meteo air-quality
provider for the predefined Bangladesh locations. No separate data
purchase or scraping is used.

## Cleaning

Implemented in `src/baymaxxing/forecasting/dataset.py`:

- sort readings by time;
- drop duplicate timestamps (the last value wins);
- drop missing AQI values and values outside the valid 0-500 range;
- a training sample is only built when its lag hours and its target
  hour are truly consecutive, so gaps in the history are skipped
  instead of being filled with invented values.

## Features and target

For each usable hour, the features are the AQI of the current and
previous two hours (`lag_1h`, `lag_2h`, `lag_3h`), the 3-hour and
24-hour rolling means, hour of day encoded as sine/cosine, and the
weekday. The target is the next hour's AQI. The S3-02 model applies
this one-hour model repeatedly to build the 24-hour forecast.

## Train/test split

Chronological split (default 80% train, 20% test). The data is a time
series, so it is never shuffled: shuffling would leak future readings
into training and overstate accuracy.

## Export

```bash
cd src
python -m baymaxxing.forecasting.dataset --db <database> --location-id <id> --out ml_dataset.csv
```

## Limitations

- History only exists for locations and times the app has actually
  fetched, so coverage can be sparse and uneven between locations.
- Provider AQI is modelled data, not a measurement from a local
  ground sensor at that exact place, so it carries provider error.
- A short history (days to a few weeks) cannot capture seasonal
  patterns such as winter inversions or monsoon washout, and unusual
  events (fires, dust storms) are rare in the training data.
- Because of the above, forecast accuracy must be reported from the
  held-out test split only (S3-02) and must not be overstated; the
  statistical baseline remains the fallback (S3-03).
