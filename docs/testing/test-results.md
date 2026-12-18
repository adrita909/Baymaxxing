# System test results — TC-01 to TC-16 (S4-05)

Executed 2026-12-19 (Asia/Dhaka) on `dev` `f05af49` plus this
integration set, headless Qt (`QT_QPA_PLATFORM=offscreen`), network
replaced with deterministic fakes (live Open-Meteo was not called;
provider parsing/failure paths are covered by
`tests/test_open_meteo_provider.py` / `tests/test_aqi_service.py`).

TC definitions are **reconstructed** from the acceptance criteria in
`docs/trello/cards.csv` — the original TC table is not in the repo.
Each TC is executed by `tests/test_system_integration.py`
(`test_tcNN_*`); run:
`PYTHONPATH=src python -m pytest tests/test_system_integration.py -q`

Full suite: baseline on `dev` `f05af49` 208 tests; with this set
230 passed.

| TC | Requirement | Steps (automated) | Expected | Actual | Result |
|---|---|---|---|---|---|
| TC-01 | FR-02 (S2-04) | Open dashboard, select Sylhet division + location | Dashboard updates for selection | Label "Sylhet, Sylhet", AQI 142 shown | Pass |
| TC-02 | FR-03 (S2-05) | Refresh dashboard with full fake reading | AQI, category, 6 pollutants, timestamp, source shown | All shown; category "Unhealthy for Sensitive Groups"; Open-Meteo attribution | Pass |
| TC-03 | FR-04 (S2-02) | Reading with SO2 missing; reading 2 days old | Partial/stale labelled, missing stays empty | PARTIAL + missing=[so2], so2=None; STALE status | Pass |
| TC-04 | FR-06 (S3-03) | First forecast method unavailable, second works; all unavailable | Falls through, method labelled; None if none | "statistical" chosen, 24 points; None when all fail | Pass |
| TC-05 | FR-07 (S3-05) | General advisory AQI 175 in EN and BN | Advice+tips+disclaimer both languages | Both produced, BN differs from EN | Pass |
| TC-06 | FR-08 (S3-06) | Advice AQI 120 for respiratory vs general profile | Sensitive warns at 101, general not until 151 | Warning only for respiratory; BN variant differs | Pass |
| TC-07 | FR-09 (S3-07) | Planner over forecast with a 40-AQI window; empty forecast | Lowest windows returned; empty -> none | Best window avg 40; None -> [] | Pass |
| TC-08 | FR-10 (S2-06) | Register; duplicate email; bad email; short password | Valid registers; invalid rejected | As expected, AuthError raised | Pass |
| TC-09 | FR-10 (S2-06) | Logout; wrong-password login; correct login; logout | Wrong rejected, correct succeeds | As expected | Pass |
| TC-10 | FR-12 (S3-08) | Diary add/update/list/delete | CRUD works for owner | As expected | Pass |
| TC-11 | FR-12/NFR-04 (S3-08) | Duration 0/1441, future date, AQI 501, bad location, other-user delete | All rejected | DiaryError each time | Pass |
| TC-12 | FR-13 (S3-09) | Entries today 60m + yesterday 30m; daily/weekly summary | Daily 60/1, weekly 90/2 | As expected | Pass |
| TC-13 | FR-15 (S3-10) | Switch to Bangla, reopen with same store | UI Bangla, preference persists | Persisted "bn", reopened in Bangla | Pass |
| TC-14 | FR-17 (S4-01) | Wrong-password delete; correct delete with profile/diary/saved location | Wrong deletes nothing; correct cascades all | User/profile/diary/saved gone; login fails | Pass |
| TC-15 | NFR-03 (S2-02) | Provider raises timeout, no cache; then with cached reading | Unavailable (nothing fabricated); stale cache served | UNAVAILABLE record=None; then STALE AQI 142 | Pass |
| TC-16 | NFR-05 (S2-06) | Register two users, same password; inspect stored hash | Salted hashes differ, no plaintext | As expected | Pass |

## Integration smoke (S3-12)
- Every screen navigable as guest except private diary/summary/
  profile (redirect to login). No placeholders remain (S3-11
  historical chart merged in PR #36).
- Guest end-to-end: dashboard -> locations -> forecast -> advisory
  -> planner -> settings; diary redirects to login.

## Bugs found during S4-05/S4-07 and fixed here (with regression tests)
1. Forecast selector aborted on unexpected provider/ML errors
   (only `ForecastUnavailableError` fell through). Fixed: any method
   error falls through. Test: `test_s4_07_selector_falls_through_on_unexpected_error`.
2. Planner kept showing previous location's windows under the new
   location name. Fixed: clearing on location change. Test:
   `test_s4_07_planner_clears_windows_on_location_change`.
3. ML forecast could anchor to stale stored history and present it
   as the next 24 hours. Fixed: unavailable if last reading >48h old.
4. Windows demo risk: `ZoneInfo("Asia/Dhaka")` needs `tzdata` on
   Windows. Fixed: conditional `tzdata` in requirements.txt.
5. Chart renderer MemoryError on Windows: every chart created a
   Matplotlib canvas at window construction and rendered even when
   empty, exhausting renderer memory across many windows
   (`RendererAgg` bad allocation via `tight_layout`). Fixed: canvas
   is created lazily on first non-empty data, empty charts never
   render, and renderer failure falls back to Qt-painted bars.
   Regression tests:
   `test_chart_canvas_is_lazy_and_empty_render_allocates_nothing`,
   `test_chart_render_failure_falls_back_instead_of_crashing`.

## Known issues deferred (Trello-ready, not fixed here)
- **History backfill is manual.** Since S3-11 (PR #36) the History
  screen's Refresh fetches and stores the past week when empty, but
  nothing backfills automatically, so ML/statistical forecasts are
  still starved on a fresh DB until History is refreshed per location.
- **BUG: network/ML refresh blocks GUI thread** (worst case ~33s
  frozen on repeated timeouts). Needs background worker; risky to
  rush before demo — demo fallback in `docs/demo-script.md`.
- **BUG: language switch partial** — dashboard/locations/diary/
  summary/profile/login stay English in Bangla mode; preference is
  per-device (QSettings), not per-account.
- Forecast/planner need manual Refresh on first visit; dashboard
  timestamp is UTC while forecast/planner use Asia/Dhaka.
