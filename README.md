# Baymaxxing

A PySide6 desktop application for tracking air quality (AQI) in Bangladesh,
viewing a 24-hour forecast, reading health advice in Bangla or English, and
keeping a personal exposure diary. Built by Group 07, Section M as a
software engineering course project, developed in sprints tracked on Trello.

- **GitHub:** <https://github.com/adrita909/Baymaxxing>
- **Trello board:** <https://trello.com/b/dUVBLHyk>

## Features

Available to everyone, including guests (no account needed):

- **Dashboard** — current AQI, colour-coded category, pollutant summary
  (PM2.5, PM10, CO, NO2, SO2, O3), data timestamp and source label for the
  selected location.
- **36 predefined locations** grouped by the 8 divisions of Bangladesh.
- **Missing / stale / failure handling** — if the provider is unreachable or
  data is missing, the app shows a stale or unavailable state instead of
  crashing or inventing values.
- **24-hour forecast** — chart and timeline with the forecast method labelled.
  The method is chosen automatically: a machine-learning model when enough
  stored history exists, otherwise the provider forecast, otherwise a
  statistical baseline. If none can produce a forecast, an
  unavailable-data notice is shown.
- **Health advisory** — general advice per AQI category in Bangla and
  English, with a non-diagnostic disclaimer. Logged-in users with a health
  profile get profile-adjusted advice.
- **Safe-time planner** — comparatively lower-AQI periods taken from the
  forecast, with a note that conditions may change.
- **Bangla / English language switch** — the preference is persisted across
  restarts.
- **Historical AQI chart** — stored hourly history for the selected
  location with summary and table; Refresh fetches and saves the past
  week when nothing is stored yet, with an explicit empty state.

Available to registered users:

- **Registration, login and logout** — local accounts; passwords are stored
  only as salted `hashlib.scrypt` hashes, never in plaintext.
- **Health profile** — one of 7 profiles (General, Child, Elderly, Pregnant,
  Asthma or respiratory, Heart condition, Outdoor worker). Voluntary and
  deletable.
- **Saved locations** — save preferred locations and select them quickly.
- **Exposure diary** — add, edit, view and delete records (date, duration,
  activity, location, AQI).
- **Exposure summaries** — daily and weekly summaries with a simple
  visualisation and an empty-state message.
- **Delete account** — confirmed deletion of the account together with its
  profile, diary entries and saved locations.
- **Admin panel (OPT-01, optional)** — admin accounts can edit the
  `advice_rules` text (per AQI category and profile, English and Bangla)
  and the per-profile warning `thresholds`; edits apply to the health
  advisory immediately, and defaults can be restored. The card is
  optional and says to confirm with the teacher; it was implemented
  because time allowed. To make an account an admin, either set
  `BAYMAXXING_ADMIN_EMAILS` (comma-separated emails) before registering
  that account, or update an existing account in SQLite:
  `UPDATE users SET role = 'admin' WHERE email = 'you@example.com';`
  then log in again. Non-admins never see the panel, and the service
  layer rejects their edits regardless of the UI.

## Requirements

- Python 3 with `pip` (the code uses modern type syntax such as
  `User | None`, so a recent Python 3.10+ is needed)
- Packages in [`requirements.txt`](requirements.txt):
  `PySide6>=6.6`, `matplotlib>=3.8`, `pytest>=8.0`, `scikit-learn>=1.3`
- An internet connection for live AQI data. Without one, the app falls back
  to the last saved reading (marked stale) or an unavailable state; account,
  profile, diary and summary features work offline against the local
  database.

If `scikit-learn` is not installed the app still runs: the ML forecast
strategy reports itself unavailable and the selector falls back to the
provider or statistical method.

## Setup and run

The application package lives under `src/`, so `src` must be on
`PYTHONPATH` when running it or the tests. Local data is stored in a SQLite
file named `baymaxxing.db`, created automatically in the folder you launch
from (it is git-ignored).

### Windows (PowerShell)

From the repository root:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe -m baymaxxing
```

Run the tests:

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe -m pytest
```

### macOS / Linux (bash)

From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m baymaxxing
```

Run the tests:

```bash
PYTHONPATH=src .venv/bin/python -m pytest
```

With all requirements installed: **230 tests pass** (208 on `dev`
`f05af49` before the all-members integration set).

## Architecture summary

A layered desktop application; see [`docs/architecture.md`](docs/architecture.md)
for the full design, diagrams and decisions.

| Layer | Folder | Responsibility |
| --- | --- | --- |
| Presentation | `src/baymaxxing/gui/` | PySide6 screens and navigation. Screens call services only — never SQL or the API directly. |
| Application | `src/baymaxxing/services/`, `src/baymaxxing/forecasting/` | Business logic: AQI, auth, profile, locations, advisory, planner, diary, translation, and the forecast strategies + selector. |
| Domain | `src/baymaxxing/domain/` | Models (`User`, `HealthProfile`, `Location`, `AQIRecord`, `Forecast`, `ExposureRecord`, …) and the AQI category mapping. Imports nothing from the other layers. |
| Data | `src/baymaxxing/data/` | `DatabaseRepository` — all SQL, parameterised queries, SQLite schema in `schema.sql`. |
| Providers | `src/baymaxxing/providers/` | All external API code behind the `AQIProvider` abstraction; currently `OpenMeteoProvider`. |

Key design points:

- **Forecast selection:** ML (if validated and enough data) → provider
  forecast → statistical baseline → "forecast unavailable". The result
  always carries its method name, which the UI displays.
- **Guests** can use the dashboard, locations, forecast, advisory, planner
  and language switch. Profile, diary, summaries, saved locations and
  account deletion require login, enforced in the services, not just hidden
  in the UI.
- **Passwords** use salted `hashlib.scrypt`.
- Time is stored in UTC and displayed in Bangladesh time.

## Data source and attribution

Air quality data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0),
from the Copernicus Atmosphere Monitoring Service (CAMS). The same
attribution is shown on the dashboard in the app. No API key is required.

## Limitations

- Provider AQI is **modelled data**, not a measurement from a ground sensor
  at the exact place, so it carries provider error.
- The 36 locations use **approximate city-centre coordinates**.
- The ML model trains per location on readings the app has actually stored,
  so history can be sparse; it needs at least 50 training samples, uses no
  weather inputs, and recursive 24-hour prediction accumulates error.
  Accuracy is reported only from a held-out test split — see
  [`docs/ml-dataset.md`](docs/ml-dataset.md) and
  [`docs/ml-model.md`](docs/ml-model.md).
- Health advice is general information only and **non-diagnostic**.
- Accounts are local to one machine (SQLite); there is no sync or server.

## Team

Group 07, Section M:

- **Abu Bakar** (Rawnak) — accounts, health profile, saved locations,
  profile-adjusted advice, exposure diary, summaries, delete account, and
  their unit tests.
- **Adrita Saiyara** — GUI foundation, guest access, location selection,
  dashboard, forecast view, general advisory, safe-time planner, language
  switch.
- **Abrarul Karim** — architecture, Open-Meteo provider, missing/stale
  handling, statistical forecast, ML dataset/model/selector.

Card ownership per sprint is recorded in
[`docs/trello/cards.csv`](docs/trello/cards.csv).

## Documentation index

| Document | Contents |
| --- | --- |
| [`docs/architecture.md`](docs/architecture.md) | System architecture, class design, decisions (S1-03) |
| [`docs/ml-dataset.md`](docs/ml-dataset.md) | Historical dataset: source, cleaning, features, split (S3-01) |
| [`docs/ml-model.md`](docs/ml-model.md) | ML forecast model, validation metrics, limitations (S3-02) |
| [`docs/final-report.md`](docs/final-report.md) | Requirements traceability, sprint history, testing summary, limitations (S4-08) |
| [`docs/sprint-review-retrospective.md`](docs/sprint-review-retrospective.md) | Sprint review/retrospective notes reconstructed from Git and Trello history (S1-07, S2-10) |
| [`docs/demo-script.md`](docs/demo-script.md) | Timed end-to-end demonstration script and rehearsal checklist (S4-09) |
| [`docs/testing/test-results.md`](docs/testing/test-results.md) | TC-01…TC-16 integration/system test results (S4-05, added with this documentation set) |
| [`docs/wireframes/README.md`](docs/wireframes/README.md) | Wireframes and clickable Figma prototype (S1-06) |
| [`docs/trello/README.md`](docs/trello/README.md) | Trello board export: cards, owners, acceptance criteria |
| [`PROJECT_FEATURES.md`](PROJECT_FEATURES.md) | Early implemented-features log (Sprint 1–2) |
