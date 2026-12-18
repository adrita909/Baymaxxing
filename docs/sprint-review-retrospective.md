# Sprint Review and Retrospective Notes

Cards S1-07 (Sprint 1 planning, review and retrospective) and S2-10
(Sprint 2 review and retrospective), with brief Sprint 3/4 notes.

> **How this document was produced — please read first.**
> No sprint notes existed in `docs/` before this file, so the acceptance
> criteria "notes saved in /docs" (S1-07) and "notes saved; backlog and
> risks updated" (S2-10) were unmet. This document fills that gap by
> **reconstruction from Git and Trello history only**: the commit/PR log of
> `origin/dev`, and the board export in `docs/trello/` (`cards.csv`,
> `board-export.json`, screenshots). It contains **no meeting minutes, no
> quotes, and no claims about discussions that are not visible in that
> history**. Anything that reads like an observation below is an inference
> from merge order, PR titles and card ownership, and is labelled as such.
> If the team has real notes from the ceremonies, they should replace or
> supplement this reconstruction.

## Sprint 1 — foundations (S1-07)

Planned (from `docs/trello/cards.csv`): S1-01 backlog refinement, S1-02
repo and Git workflow, S1-03 architecture, S1-04 SQLite schema/repository,
S1-05 GUI foundation, S1-06 wireframes, S1-07 ceremonies.

What the history shows was delivered:

- Trello board export and sprint plan merged first (PR #1), with the board
  link added to the README — the backlog existed before code.
- Architecture and class structure documented in `docs/architecture.md`
  (PR #2, S1-03), including the layered design and `ForecastStrategy`
  abstraction that the later sprints actually followed.
- PySide6 main window, sidebar navigation and placeholder screens
  (PR #3, S1-05), followed by a GUI foundation merge (PR #6). The
  placeholder-screen registry (`gui/screens.py`) from this sprint is what
  let later sprints swap in real screens without touching navigation.
- Wireframes and a clickable Figma prototype recorded in
  `docs/wireframes/README.md` (S1-06), covering all 11 planned screens.
- The SQLite schema and `DatabaseRepository` (S1-04) are in the codebase
  (`src/baymaxxing/data/`); no separate PR title in the `dev` log names
  S1-04, so its exact merge point cannot be pinned down from PR titles
  alone.

Observations inferred from the history:

- Early branch flow was unsettled: the log contains merges between `main`
  and `dev` in both directions (e.g. "Merge branch 'main' into dev",
  "Merge branch 'dev' into main") and a "Test push" PR (#4). The
  convention that feature PRs merge into `dev` was only clearly in place
  from Sprint 2 onwards.
- S1-07's own acceptance criterion (notes saved in `/docs`) was not met at
  the time; this file is the late remedy, and it is a reconstruction, not
  the original notes.

## Sprint 2 — core tracking and accounts (S2-10)

Planned: S2-01 provider, S2-02 missing/stale handling, S2-03 guest access,
S2-04 locations, S2-05 dashboard, S2-06 auth, S2-07 profile, S2-08
statistical forecast, S2-09 saved locations, S2-10 review/retrospective.
The S2-10 card describes the review demo as "AQI tracking, accounts and
baseline forecast".

What the history shows was delivered, in merge order:

| PR | Card(s) | What landed |
| --- | --- | --- |
| #11 | S2-01 | Open-Meteo AQI provider behind the provider abstraction |
| #13 | S2-03 | Guest access and private-feature restriction |
| #18, then #21 | S2-02 | Missing/stale/API-failure handling, then a fix PR for the same card |
| #19, #20 | S2-08 | Statistical baseline 24-hour forecast, then reworked onto the project models |
| #22 | S2-04 | Location selection (merged from the feature branch) |
| #23 | S2-06, S2-07, S2-09 | Registration/login/logout with salted hashing, health profile, saved locations |
| #24 | S2-04, S2-05 | Location selection and dashboard |

So by the end of Sprint 2 the review demo scope on the card — AQI tracking
(provider + dashboard + locations), accounts (auth + profile + saved
locations) and the baseline forecast — was all present on `dev`, plus
guest access and failure handling.

Observations inferred from the history:

- **Two cards needed a second pass.** S2-02 landed in #18 and needed a fix
  PR (#21); S2-08 landed in #19 and was reworked in #20 to sit on the
  project models. Inference: first implementations were merged before they
  fully matched the shared models/failure cases, and the correction cost a
  second PR each. A "check against domain models + failure cases before
  opening the PR" step would have caught both earlier.
- **Work was batched by owner.** #23 bundled three of one member's cards
  and #24 bundled two of another's. That kept PR count low, but each PR
  was large; smaller per-card PRs would have been easier to review.
- **Branch confusion persisted into Sprint 2.** PRs #14, #16 and #17 are
  merges of `main`/`dev` into each other rather than feature work.
  Inference: the `dev`-as-integration-branch rule was still being learned;
  it is now documented in `docs/final-report.md` §6.
- **S2-10 itself left no notes in the repo**, same gap as S1-07. This
  section is the reconstruction.

## Sprint 3 — forecast, advice, diary (brief)

Delivered on `dev`: S3-06 profile-adjusted advice, S3-08 diary and S3-09
summaries (#25); S3-10 language switch (#28, after a revert of an earlier
attempt and a re-merge — visible in the log as a revert commit followed by
the same feature landing again); S3-04 forecast view (#29); S3-05 general
advisory (#30); S3-07 planner (#32); S3-01 ML dataset (#33); S3-02 ML
model (#34); S3-03 method selector (#35).

Observations inferred from the history:

- The revert-and-remerge of S3-10 suggests the first attempt broke
  something on `dev` and was backed out rather than fixed forward — a
  reasonable recovery, but it means `dev` briefly carried a known-bad
  state. Running the full test suite before merging would reduce this.
- **S3-11 (historical AQI chart, FR-16) landed last** (PR #36, after
  S4-01/S4-03), completing the Sprint 3 feature cards; its Refresh
  backfills the past week of history per location.
- S3-12 (module integration) has no dedicated PR; integration happened
  incrementally through the feature merges into `dev`. Its acceptance
  wording ("end-to-end flows work on main branch") still depends on syncing
  `main` with `dev`.

## Sprint 4 — deletion, tests, delivery (brief)

Delivered: S4-01 delete account and S4-03 unit tests (#27 into `dev`; the
same work also reached `main` via #26, which is why `main`'s content dates
from the S4 merge). S4-05 system test results, S4-08 documentation and
S4-09 demo preparation are delivered with the documentation set that
includes this file (`docs/final-report.md`,
`docs/testing/test-results.md`, `docs/demo-script.md`, README).

Still open: S4-02 test card (tests in that area exist from feature
PRs, but the card was never closed out; S4-04 merged in PR #37), S4-06
usability testing (not carried out), S4-07 final regression pass (this
set), and optional OPT-01 admin panel (excluded pending teacher
confirmation).

Observation inferred from the history: Sprint 4 cards were delivered out
of numeric order and partly ahead of Sprint 3 (S4-01/S4-03 merged before
several S3 cards). That was harmless because the work was independent, but
it is why `main` and `dev` diverged in content and why the final
`dev` → `main` sync in the final report §6 is necessary.

## Updated risks and backlog

This is the "backlog and risks updated" output for S2-10, brought up to
date at the end of Sprint 4. Risks are stated from repository evidence,
not from a risk register (none exists in `docs/`).

| # | Risk / backlog item | Evidence | Mitigation / next step |
| --- | --- | --- | --- |
| 1 | History backfill is manual; ML/history starved on fresh DB | S3-11 (#36) backfills only on History Refresh | Refresh History for the demo location while online before the demo |
| 2 | No usability evidence (NFR-01) | S4-06 has no PR, notes or findings | Run the 3–5 person task test from the card, or report it honestly as not done |
| 3 | `main` lags `dev`; markers may check `main` | `origin/main` tip is the S4 merge (#26); Sprint 3 merges are only on `dev` | PR `dev` → `main` after the documentation set merges, then tag/release from `main` |
| 4 | Live demo depends on network/provider | Dashboard/forecast call Open-Meteo; failure states exist (S2-02) but a dead network makes for a flat demo | Rehearse the offline fallback in `docs/demo-script.md`; pre-fetch readings so stale data and the statistical forecast can be shown |
| 5 | ML forecast may be unavailable or weak on a fresh machine | Needs ≥50 stored samples per location and scikit-learn (`docs/ml-model.md`) | Demo on a machine/database with stored history, or present the provider/statistical label honestly — the selector label is part of the design |
| 6 | Test card S4-02 open despite existing tests | S4-04 closed by PR #37; no PR titled S4-02, related test modules exist | Close it out against the existing suite or add the missing cases; run S4-07 regression after any fix |
| 7 | Reconstructed TC/advisory-threshold wording may differ from the proposal | Original TC text and threshold table are not in the repo (see final report §5) | Team to check against the proposal document and correct `docs/testing/test-results.md` / thresholds if they differ |
| 8 | OPT-01 admin panel scope creep | Card requires teacher confirmation first | Keep excluded unless the teacher confirms |
| 9 | Sprint notes habit | S1-07 and S2-10 both left no notes; this file is a reconstruction | Save real notes in `docs/` at each future ceremony |
