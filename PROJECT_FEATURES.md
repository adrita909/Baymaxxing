# Implemented Features

Status against `dev` after the all-members integration set
(S2-10, S3-12, S4-05, S4-07, S4-08, S4-09). Card details:
`docs/trello/cards.csv`. Test evidence: `docs/testing/test-results.md`.

## Sprint 1 — foundations
- S1-01 Requirements/backlog, S1-02 repo/workflow, S1-03 architecture
  (`docs/architecture.md`), S1-04 SQLite schema + `DatabaseRepository`,
  S1-05 PySide6 main window/navigation, S1-06 wireframes
  (`docs/wireframes/`), S1-07 ceremonies (notes reconstructed in
  `docs/sprint-review-retrospective.md`).

## Sprint 2 — tracking, accounts, baseline forecast
- S2-01 Open-Meteo AQI provider; S2-02 missing/stale/failure handling
  (no fabricated values); S2-03 guest access; S2-04 location selection
  (36 locations, 8 divisions); S2-05 dashboard (AQI, category,
  pollutants, timestamp); S2-06 registration/login/logout with salted
  scrypt hashing; S2-07 health profiles (7); S2-08 statistical 24-hour
  forecast; S2-09 saved locations; S2-10 review/retrospective notes.

## Sprint 3 — prediction and advice
- S3-01 historical dataset preparation; S3-02 ML forecast with
  held-out MAE/RMSE; S3-03 automatic method selector with source
  label; S3-04 forecast view; S3-05 general advisory EN/BN; S3-06
  profile-adjusted advice; S3-07 safe-time planner; S3-08 exposure
  diary CRUD; S3-09 daily/weekly summaries; S3-10 Bangla/English
  switch with persisted preference; S3-11 historical AQI chart with
  summary/empty state (Refresh backfills the past week); S3-12 module
  integration.

## Sprint 4 — hardening and delivery
- S4-01 delete account + personal records; S4-03 auth/profile/diary/
  database unit tests; S4-04 advisory/planner/language/UI unit tests;
  S4-05 system testing TC-01–TC-16
  (`docs/testing/test-results.md`); S4-07 regression testing and
  fixes; S4-08 documentation/README/final report; S4-09 demo script
  and delivery checklist (`docs/demo-script.md`).
- OPT-01 (optional) admin panel: admin-role accounts edit
  `advice_rules` and warning `thresholds`; service-layer role check,
  reset-to-defaults. Card says confirm with teacher — implemented
  because time allowed.
