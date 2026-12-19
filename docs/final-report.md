# Baymaxxing — Final Report

Group 07, Section M. Card S4-08 (documentation, README and final report).
Team: Abu Bakar (Rawnak), Adrita Saiyara, Abrarul Karim.

Baymaxxing is a PySide6 desktop application for tracking air quality (AQI)
in Bangladesh: current AQI and pollutants for 36 predefined locations, a
labelled 24-hour forecast (ML, provider, or statistical), health advice in
Bangla and English adjusted by an optional health profile, a safe-time
planner, and — for registered users — saved locations, an exposure diary
with daily/weekly summaries, and confirmed account deletion.

This report is written against the `dev` branch state that includes PRs up
to #35 (S3-03). Where something is not finished, it is marked as such
rather than described as done.

## 1. Requirements traceability

Requirement IDs and card mapping are taken from
[`docs/trello/cards.csv`](trello/cards.csv). "Tests" names the automated
test modules under `tests/` that cover the requirement; the TC-01…TC-16
system test results are recorded separately in
[`docs/testing/test-results.md`](testing/test-results.md) (S4-05).

### Functional requirements

| Req. | Requirement (from card) | Card(s) | Implementation | Tests | Status |
| --- | --- | --- | --- | --- | --- |
| FR-01 | Guest access without account | S2-03 | `gui/login_page.py` ("Continue as Guest"), `services/session.py`, `gui/main_window.py` | `test_session.py`, `test_gui_smoke.py` | Done (PR #13) |
| FR-02 | Location selection, 36 predefined locations by division | S2-04 | `services/location_service.py` (`PREDEFINED_LOCATIONS`), `gui/locations_screen.py`, `gui/dashboard_screen.py` | `test_location_service.py`, `test_dashboard.py` | Done (PRs #22, #24) |
| FR-03 | Current AQI, category, pollutants, timestamp via external API | S2-01, S2-05 | `providers/open_meteo.py`, `providers/base.py`, `services/aqi_service.py`, `domain/aqi_category.py`, `gui/dashboard_screen.py` | `test_open_meteo_provider.py`, `test_aqi_service.py`, `test_dashboard.py` | Done (PRs #11, #24) |
| FR-04 | Missing, stale data and API failure handling | S2-02 | `services/aqi_service.py`, `services/aqi_status.py`, `services/aqi_errors.py`, `gui/dashboard_screen.py` | `test_aqi_service.py`, `test_open_meteo_provider.py` | Done (PRs #18, #21) |
| FR-05 | 24-hour forecast (statistical baseline, ML model, forecast view) | S2-08, S3-01, S3-02, S3-04 | `forecasting/statistical.py`, `forecasting/dataset.py`, `forecasting/ml.py`, `forecasting/external.py`, `services/forecast_service.py`, `gui/forecast_screen.py` | `test_statistical_forecast.py`, `test_s3_01_dataset.py`, `test_s3_02_ml_model.py`, `test_s3_04_forecast.py` | Done (PRs #19, #20, #29, #33, #34) |
| FR-06 | Automatic forecast method selection with source label | S3-02, S3-03 | `services/forecast_service.py` (ML → provider → statistical), `forecasting/base.py`, `gui/forecast_screen.py` | `test_s3_03_selector.py`, `test_s3_02_ml_model.py` | Done (PRs #34, #35) |
| FR-07 | General AQI health advisory, Bangla and English | S3-05 | `services/advisory_service.py`, `gui/advisory_screen.py`, `i18n/en.json`, `i18n/bn.json` | `test_s3_05_advisory.py`, `test_advisory_service.py` | Done (PR #30) |
| FR-08 | Profile-adjusted health advice | S3-06 | `services/advisory_service.py` (per-profile warning thresholds), `gui/advisory_screen.py` | `test_advisory_service.py` | Done (PR #25) |
| FR-09 | Safe-time planner (lower-AQI periods) | S3-07 | `services/planner_service.py`, `gui/planner_screen.py` | `test_s3_07_planner.py` | Done (PR #32) |
| FR-10 | Registration, login, logout with salted password hashing | S2-06 | `services/auth_service.py` (salted `hashlib.scrypt`), `gui/login_page.py` | `test_auth_service.py` | Done (PR #23) |
| FR-11 | Health profile management (7 profiles, voluntary) | S2-07 | `services/profile_service.py`, `gui/profile_screen.py`, `domain/models.py` | `test_profile_service.py` | Done (PR #23) |
| FR-12 | Exposure diary CRUD | S3-08 | `services/diary_service.py`, `gui/diary_screen.py` | `test_diary_service.py` | Done (PR #25) |
| FR-13 | Weekly and daily exposure summaries | S3-09 | `services/diary_service.py`, `gui/summary_screen.py` | `test_diary_service.py` | Done (PR #25) |
| FR-14 | Save preferred locations | S2-09 | `services/location_service.py`, `gui/locations_screen.py`, `data/repository.py` | `test_location_service.py` | Done (PR #23) |
| FR-15 | Bangla/English language switch, persisted | S3-10 | `services/translator.py`, `i18n/en.json`, `i18n/bn.json`, `gui/settings_screen.py`, `gui/main_window.py` | `test_s3_10_language.py` | Done (PR #28) |
| FR-16 | Historical AQI chart | S3-11 | `gui/history_screen.py` (chart, summary, table; Refresh backfills past week) | `test_s3_11_history.py` | Done (PR #36) |
| FR-17 | Delete account and personal records | S4-01 | `services/auth_service.py` (`delete_account`), `data/repository.py` (`delete_user`), `gui/settings_screen.py` (confirmation dialog) | `test_delete_account.py` | Done (PR #27) |

All 17 functional requirements are implemented.

### Non-functional requirements

The full NFR wording is not stored in this repository; the table below
covers the NFRs referenced by the Trello cards and `docs/architecture.md`,
with the meaning inferred from those references. NFR-02 and NFR-08 are not
referenced by any card or document in the repo, so their status cannot be
verified from repository evidence and they are not claimed here.

| Req. | Referenced by | How it is addressed | Status |
| --- | --- | --- | --- |
| NFR-01 | S1-05, S1-06 (GUI/wireframes), S4-06 (usability testing) | Consistent PySide6 navigation and screens built from the S1-06 wireframes. **Usability testing with 3–5 users (S4-06) has not been carried out**, so there is no recorded usability evidence. | Partially done |
| NFR-03 | S2-02, architecture | Missing/stale/unavailable states instead of crashes or fabricated values; network calls run off the GUI thread. | Done |
| NFR-04 | S1-04, S3-08 | SQLite storage via `DatabaseRepository`, parameterised queries only; diary validation and ownership enforced in the service. | Done |
| NFR-05 | S2-06 | Salted `hashlib.scrypt` password hashing; no plaintext passwords. | Done |
| NFR-06 | S1-04, S2-07, S4-01 | Health profile is voluntary and deletable; account deletion removes profile, diary and saved locations. | Done |
| NFR-07 | S1-02, S1-03, S4-02, S4-03, S4-04 | Layered architecture, feature-branch/PR workflow, automated test suite (see §4). S4-03 (auth/profile/diary/database, PR #27) and S4-04 (advisory/planner/language/UI, PR #37) are merged; **S4-02 (AQI/forecast/history) remains open as a card**, although tests in those areas already exist from the feature PRs (e.g. `test_s3_03_selector.py`, `test_s3_11_history.py`). | Partially done |
| NFR-09 | S3-10 | Bangla/English UI and advice with persisted preference. | Done |
| NFR-10 | S3-03, S3-04 | Forecast method/source label and limitations note shown with every forecast; unavailable state instead of a fabricated forecast. | Done |
| NFR-11 | S1-03, architecture | Documented layered architecture and class design in `docs/architecture.md`. | Done |

### Optional scope

OPT-01 (admin panel to manage advice and thresholds) appears in the
architecture and use-case diagrams but not in the FR list. The card
says to confirm with the teacher and do it only if time allows; it has
now been implemented on that basis: admin-role accounts (role column
or `BAYMAXXING_ADMIN_EMAILS`) can edit `advice_rules` and warning
`thresholds`, enforced in the service layer, with reset-to-defaults.
Teacher confirmation is still worth recording.

## 2. Architecture

Full design: [`docs/architecture.md`](architecture.md) (S1-03). Summary:

- **Presentation** (`src/baymaxxing/gui/`) — PySide6 screens registered in
  `gui/screens.py`; screens call services only, never SQL or the API.
  Every screen is a real widget; no placeholders remain.
- **Application** (`src/baymaxxing/services/`, `src/baymaxxing/forecasting/`)
  — `AQIService`, `AuthService`, `ProfileService`, `LocationService`,
  `HealthAdvisoryService`, `ExposureDiaryService`, `ForecastService`,
  `Translator`, and the forecast strategies. Login requirements for private
  features are enforced here, not only in the UI.
- **Domain** (`src/baymaxxing/domain/`) — models and the single US-band AQI
  category mapping; imports nothing from other layers.
- **Data** (`src/baymaxxing/data/`) — `DatabaseRepository` owns all SQL
  (parameterised) against SQLite; schema in `data/schema.sql`; the database
  file `baymaxxing.db` is created in the launch folder.
- **Providers** (`src/baymaxxing/providers/`) — `AQIProvider` abstraction
  with `OpenMeteoProvider` as the implementation.

OOP principles, as designed in S1-03 and present in the code: abstraction
(`ForecastStrategy`, `AQIProvider`), inheritance (ML / external /
statistical strategies), polymorphism (`ForecastService` calls `predict()`
on any strategy), encapsulation (SQL inside `DatabaseRepository`), and
composition (services receive repository/provider objects).

Forecast selection order: ML if it has enough validated history (≥50
training samples and scikit-learn installed), then the provider forecast,
then the statistical baseline; otherwise "forecast unavailable". The chosen
method is labelled in the UI. ML details and honest accuracy reporting:
[`docs/ml-dataset.md`](ml-dataset.md), [`docs/ml-model.md`](ml-model.md).

Data source: air quality data by Open-Meteo.com (CC BY 4.0), from the
Copernicus Atmosphere Monitoring Service (CAMS); attribution is shown on
the dashboard.

## 3. Sprint history

Reconstructed from the Git history of `origin/dev` (PR numbers are the
GitHub squash-merge numbers in the commit subjects) and the Trello export
in `docs/trello/`. Feature PRs merge into `dev`, not `main`.

| Sprint | Cards delivered | Evidence (PRs into `dev` unless noted) |
| --- | --- | --- |
| Sprint 1 — foundations | S1-01 backlog, S1-02 repo/workflow, S1-03 architecture, S1-04 schema/repository, S1-05 GUI foundation, S1-06 wireframes | #1 Trello board export, #2 architecture, #3 GUI foundation, #6 GUI foundation merge; wireframes in `docs/wireframes/` |
| Sprint 2 — core tracking and accounts | S2-01 provider, S2-02 missing/stale handling, S2-03 guest access, S2-04 locations, S2-05 dashboard, S2-06 auth, S2-07 profile, S2-08 statistical forecast, S2-09 saved locations | #11 (S2-01), #13 (S2-03), #18 + #21 fix (S2-02), #19 + #20 (S2-08), #22 (S2-04), #23 (S2-06/07/09), #24 (S2-04/05) |
| Sprint 3 — forecast, advice, diary | S3-01 dataset, S3-02 ML model, S3-03 selector, S3-04 forecast view, S3-05 general advisory, S3-06 profile advice, S3-07 planner, S3-08 diary, S3-09 summaries, S3-10 language, S3-11 historical chart | #25 (S3-06/08/09), #28 (S3-10, after a revert and re-merge), #29 (S3-04), #30 (S3-05), #32 (S3-07), #33 (S3-01), #34 (S3-02), #35 (S3-03), #36 (S3-11) |
| Sprint 4 — deletion, tests, delivery | S4-01 delete account, S4-03 unit tests, S4-04 unit tests (#37); S2-10/S3-12/S4-05/S4-07/S4-08/S4-09 all-members integration, system testing, regression fixes, documentation and demo preparation are delivered with this set | #27 (S4-01 + S4-03) into `dev`; the same work also reached `main` via #26 (see §6) |

S4-02 (#38) and S4-06 (#39) have since merged, and optional OPT-01
(admin panel) is implemented as described in §1. S3-12 (module integration) is evidenced by the merged
feature PRs working together on `dev` and the system test results; its
acceptance wording says "on main branch", which depends on the `dev` →
`main` sync in §6.

Sprint review/retrospective notes: see
[`docs/sprint-review-retrospective.md`](sprint-review-retrospective.md),
which is explicitly a reconstruction from Git/Trello history because no
sprint notes existed in `docs/` before it.

## 4. Testing summary

- **Automated suite:** `tests/` (pytest; `PYTHONPATH=src` required, see
  README). With this integration set and all requirements installed:
  **230 passed** (208 on `dev` `f05af49` before it).
- **Coverage areas:** auth and hashing, profile, diary and summaries,
  repository, delete account, session/guest rules, location service,
  dashboard, Open-Meteo provider parsing, AQI service failure handling,
  statistical forecast, ML dataset/model/selector, forecast view, general
  and profile advisory, planner, language persistence, historical chart,
  GUI smoke test, chart-renderer regression tests, and an import test
  over every module.
- **System tests TC-01…TC-16 (S4-05):** recorded in
  [`docs/testing/test-results.md`](testing/test-results.md), written
  alongside this report. That document is the authority for per-TC
  pass/fail; this report does not duplicate its table.
- **Not done:** usability testing (S4-06) — no participants, tasks or
  findings exist, so none are reported. S4-02 remains open as a card
  (see NFR-07 above); S4-04 merged in PR #37. The S4-07 regression pass and its fixes are in
  this set; see `docs/testing/test-results.md`.

## 5. Limitations and assumptions

- **TC text reconstructed.** The original TC-01…TC-16 wording is not in the
  repository; test-case descriptions in the testing document are
  reconstructed from the acceptance criteria in `docs/trello/cards.csv`.
  The same applies to the advisory thresholds below.
- **Advisory thresholds 101 / 151 are an assumption.** Sensitive profiles
  are warned from AQI 101 ("Unhealthy for Sensitive Groups") and the
  general profile from 151 ("Unhealthy"), seeded in the thresholds table
  with defaults in `services/advisory_service.py`. The exact threshold
  table from the proposal is not in the repo.
- **Approximate coordinates.** The 36 locations use approximate city-centre
  latitude/longitude (`services/location_service.py`).
- **Modelled data.** Provider AQI is modelled (CAMS via Open-Meteo), not a
  ground-sensor measurement at that place, and carries provider error.
- **ML limits.** Per-location training on stored history only; sparse or
  short history means a weak model; no weather inputs; recursive 24-hour
  prediction accumulates error; accuracy is quoted only from the held-out
  chronological test split and compared against a persistence baseline.
- **Local accounts only.** Users, profiles, diary and saved locations live
  in one SQLite file on one machine; no server, sync or password recovery.
- **Advice is non-diagnostic** general information, shown with a disclaimer.
- History backfill is
  manual (History Refresh per location), so ML/history can be sparse
  on a fresh database.

## 6. Branch state and main-branch sync

`main` lags `dev`. The tip of `origin/main` is the S4 merge (PR #26,
"Feature/s4 abu bakar"), i.e. `main` contains the system as of S4-01/S4-03
but not the later Sprint 3/4 merges (#28–#37) or this documentation set.
All integration work targets `dev`.

**Action for the team after this documentation set merges into `dev`:**
open a PR from `dev` into `main` so `main` matches the finished system
(this also satisfies S3-12's "end-to-end flows work on main branch"
wording), then create the final tag/release from `main` as part of S4-09.
Steps are in [`docs/demo-script.md`](demo-script.md).

## 7. Evidence links

- GitHub repository: <https://github.com/adrita909/Baymaxxing>
  (pull requests #1–#37 referenced above; `dev` is the integration branch)
- Trello board: <https://trello.com/b/dUVBLHyk>
- Trello export in repo: [`docs/trello/README.md`](trello/README.md),
  [`docs/trello/cards.csv`](trello/cards.csv),
  `docs/trello/board-export.json`, `docs/trello/screenshots/`
- Wireframes / clickable prototype: [`docs/wireframes/README.md`](wireframes/README.md)
- Architecture: [`docs/architecture.md`](architecture.md)
- ML documentation: [`docs/ml-dataset.md`](ml-dataset.md),
  [`docs/ml-model.md`](ml-model.md)
- System test results: [`docs/testing/test-results.md`](testing/test-results.md)
- Demo script: [`docs/demo-script.md`](demo-script.md)
