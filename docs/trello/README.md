# Baymaxxing Trello Board
Board name: **Baymaxxing - Group 07**. Lists: Backlog, Sprint Backlog, In Progress, Review/Testing, Done.
Labels: Sprint 1-4, Optional, priority High/Medium/Low. Card format: `[ID] Title`; each has owner, requirement ID, acceptance criteria and checklist.
Trello board link: (https://trello.com/b/dUVBLHyk)
## Evidence
- docs/trello/screenshots/ (board screenshots per sprint)
- docs/trello/board-export.json (exported from Trello)

## Backlog
### [S2-01] Integrate external AQI API with provider abstraction
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** FR-03
- **Description:** Fetch current AQI and pollutants (PM2.5, PM10, CO, NO2, SO2, O3) through a provider interface.
- **Acceptance criteria:** Current AQI, category, pollutants and timestamp are retrieved for a location.
- **Checklist:**
  - [ ] Choose API and read terms
  - [ ] Build AQIService and provider interface
  - [ ] Parse JSON to AQIRecord
  - [ ] Cache last reading
  - [ ] Credit data source
### [S2-02] Handle missing, stale data and API failures
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** FR-04, NFR-03
- **Description:** Show unavailable or stale states instead of crashing or inventing values.
- **Acceptance criteria:** TC-03 and TC-15 pass: no fabricated values, app stays usable on timeout.
- **Checklist:**
  - [ ] Detect missing values
  - [ ] Detect stale timestamps
  - [ ] Handle timeout and errors
  - [ ] Show unavailable-data notice
### [S2-03] Guest access without account
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Adrita Saiyara
- **Requirement ID:** FR-01
- **Description:** Guests can use public AQI features directly from launch.
- **Acceptance criteria:** Guest reaches dashboard, forecast, advice and planner without login.
- **Checklist:**
  - [ ] Add Continue as Guest option
  - [ ] Restrict private features to registered users
### [S2-04] Location selection (36 predefined locations by division)
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Adrita Saiyara
- **Requirement ID:** FR-02
- **Description:** Division-grouped selector with 36 urban locations.
- **Acceptance criteria:** TC-01 passes: selection updates dashboard.
- **Checklist:**
  - [ ] Prepare location list with coordinates
  - [ ] Build division and location selector
  - [ ] Link selection to AQIService
### [S2-05] Dashboard: current AQI, category, pollutants, timestamp
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Adrita Saiyara
- **Requirement ID:** FR-03
- **Description:** Main screen showing AQI value, colour category, pollutant summary and timestamp.
- **Acceptance criteria:** TC-02 passes: all available data shown.
- **Checklist:**
  - [ ] AQI category mapping function
  - [ ] Colour-coded AQI display
  - [ ] Pollutant panel
  - [ ] Timestamp and source label
### [S2-06] Registration, login, logout with salted password hashing
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** FR-10, NFR-05
- **Description:** Local accounts with hashed passwords and input validation.
- **Acceptance criteria:** TC-08, TC-09, TC-16 pass; no plaintext passwords.
- **Checklist:**
  - [ ] Registration form and validation
  - [ ] Salted hashing (e.g. bcrypt)
  - [ ] Login and logout
  - [ ] Clear error messages
### [S2-07] Health profile management (7 profiles)
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** FR-11, NFR-06
- **Description:** Select and edit profile (asthma, elderly, child, pregnant, outdoor worker, etc.). Voluntary and deletable.
- **Acceptance criteria:** Profile saved and retrievable after restart.
- **Checklist:**
  - [ ] Profile screen UI
  - [ ] Save and update in database
  - [ ] Make profile optional
### [S2-08] Statistical baseline forecast (24 hours)
- **Label:** Sprint 2 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** FR-05
- **Description:** Implement StatisticalForecastStrategy as fallback method.
- **Acceptance criteria:** 24-hour forecast produced from stored readings with method labelled.
- **Checklist:**
  - [ ] Implement strategy class
  - [ ] Generate 24 hourly values
  - [ ] Unit tests
### [S2-09] Save preferred locations
- **Label:** Sprint 2 | **Priority:** Medium
- **Owner:** Abu Bakar
- **Requirement ID:** FR-14
- **Description:** Registered users can save and select favourite locations.
- **Acceptance criteria:** Saved locations persist and load quickly.
- **Checklist:**
  - [ ] Add saved_locations storage
  - [ ] Save/remove UI
  - [ ] Show on location screen
### [S2-10] Sprint 2 review and retrospective
- **Label:** Sprint 2 | **Priority:** Medium
- **Owner:** All members
- **Requirement ID:** CO4
- **Description:** Demo AQI tracking, accounts and baseline forecast.
- **Acceptance criteria:** Notes saved; backlog and risks updated.
- **Checklist:**
  - [ ] Sprint review
  - [ ] Retrospective
  - [ ] Update Trello and risks
### [S3-01] Collect historical AQI data and prepare ML dataset
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** FR-05
- **Description:** Source historical data, clean it and create features.
- **Acceptance criteria:** Clean dataset and data limitations documented.
- **Checklist:**
  - [ ] Source historical data
  - [ ] Clean missing values
  - [ ] Feature engineering
  - [ ] Train/test split
### [S3-02] Train and validate ML forecast model
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** FR-05, FR-06
- **Description:** Build MLForecastStrategy and evaluate with held-out data.
- **Acceptance criteria:** Metrics (e.g. MAE/RMSE) recorded; accuracy not overstated.
- **Checklist:**
  - [ ] Train scikit-learn model
  - [ ] Evaluate with metrics
  - [ ] Compare with baseline
  - [ ] Document limitations
### [S3-03] Automatic forecast method selector with source label
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** FR-06, NFR-10
- **Description:** Choose ML, provider or statistical by availability and validation; show the method.
- **Acceptance criteria:** TC-04 passes.
- **Checklist:**
  - [ ] Implement selection logic
  - [ ] Display forecast source
  - [ ] Show limitations note
### [S3-04] Forecast view (24-hour chart/timeline)
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** Adrita Saiyara
- **Requirement ID:** FR-05, NFR-10
- **Description:** Chart of 24-hour forecast with method and unavailable notice.
- **Acceptance criteria:** TC forecast display shows values, timestamps and method.
- **Checklist:**
  - [ ] Build chart with Matplotlib
  - [ ] Show method label
  - [ ] Unavailable-data state
### [S3-05] General AQI health advisory (Bangla and English)
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** Adrita Saiyara
- **Requirement ID:** FR-07
- **Description:** Advice per AQI category with non-diagnostic disclaimer.
- **Acceptance criteria:** TC-05 passes.
- **Checklist:**
  - [ ] Write advice text per category
  - [ ] Bangla translations
  - [ ] Disclaimer text
### [S3-06] Profile-adjusted health advice
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** FR-08
- **Description:** HealthAdvisoryService adjusts advice and thresholds by profile.
- **Acceptance criteria:** TC-06 passes; advice remains non-diagnostic.
- **Checklist:**
  - [ ] Map profile and category to message
  - [ ] Use thresholds table
  - [ ] Unit tests
### [S3-07] Safe-time planner
- **Label:** Sprint 3 | **Priority:** Medium
- **Owner:** Adrita Saiyara
- **Requirement ID:** FR-09
- **Description:** Find comparatively lower-AQI periods from the forecast.
- **Acceptance criteria:** TC-07 passes; note that conditions may change.
- **Checklist:**
  - [ ] Planner algorithm
  - [ ] Planner UI
  - [ ] Limitations note
### [S3-08] Exposure diary CRUD
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** FR-12, NFR-04
- **Description:** Add, edit, view, delete records with date, duration, activity, location, AQI.
- **Acceptance criteria:** TC-10, TC-11 pass; invalid input rejected.
- **Checklist:**
  - [ ] Diary form and validation
  - [ ] Edit and delete
  - [ ] AQI reference lookup
### [S3-09] Weekly and daily exposure summaries
- **Label:** Sprint 3 | **Priority:** Medium
- **Owner:** Abu Bakar
- **Requirement ID:** FR-13
- **Description:** Summaries and simple visualisation.
- **Acceptance criteria:** TC-12 passes.
- **Checklist:**
  - [ ] Summary calculation
  - [ ] Weekly chart
  - [ ] Empty-state message
### [S3-10] Bangla/English language switch
- **Label:** Sprint 3 | **Priority:** Medium
- **Owner:** Adrita Saiyara
- **Requirement ID:** FR-15, NFR-09
- **Description:** Language toggle for UI and advice.
- **Acceptance criteria:** TC-13 passes.
- **Checklist:**
  - [ ] Translation file structure
  - [ ] Toggle in settings
  - [ ] Persist preference
### [S3-11] Historical AQI chart
- **Label:** Sprint 3 | **Priority:** Medium
- **Owner:** Abrarul Karim
- **Requirement ID:** FR-16
- **Description:** Show historical records as chart or summary.
- **Acceptance criteria:** Available history displayed; empty state otherwise.
- **Checklist:**
  - [ ] Query history
  - [ ] Build chart
  - [ ] Handle no data
### [S3-12] Module integration
- **Label:** Sprint 3 | **Priority:** High
- **Owner:** All members
- **Requirement ID:** All
- **Description:** Connect GUI, services, forecast, advisory, diary and database.
- **Acceptance criteria:** End-to-end flows work on main branch.
- **Checklist:**
  - [ ] Merge feature branches
  - [ ] Resolve conflicts
  - [ ] Smoke test full app
### [S4-01] Delete account and personal records
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** FR-17, NFR-06
- **Description:** Confirmed deletion of account, profile, diary and saved locations.
- **Acceptance criteria:** TC-14 passes.
- **Checklist:**
  - [ ] Confirmation dialog
  - [ ] Cascade delete
  - [ ] Test no data remains
### [S4-02] Unit tests: AQI, forecast and history modules
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** NFR-07
- **Description:** Automated tests for category mapping, selector, strategies.
- **Acceptance criteria:** Tests pass in CI/local run.
- **Checklist:**
  - [ ] AQI mapping tests
  - [ ] Forecast selection tests
  - [ ] API failure tests
### [S4-03] Unit tests: auth, profile, diary and database
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** NFR-07
- **Description:** Tests for validation, hashing, diary calculations, repository.
- **Acceptance criteria:** Tests pass.
- **Checklist:**
  - [ ] Auth tests
  - [ ] Diary tests
  - [ ] Repository tests
### [S4-04] Unit tests: advisory, planner, language and UI logic
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** Adrita Saiyara
- **Requirement ID:** NFR-07
- **Description:** Tests for advice mapping, planner and language switching.
- **Acceptance criteria:** Tests pass.
- **Checklist:**
  - [ ] Advice tests
  - [ ] Planner tests
  - [ ] Language tests
### [S4-05] Integration and system testing (TC-01 to TC-16)
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** All members
- **Requirement ID:** All
- **Description:** Execute all planned test cases and record actual results.
- **Acceptance criteria:** Pass/fail results filled in the test table.
- **Checklist:**
  - [ ] Run all test cases
  - [ ] Record results
  - [ ] Log bugs as Trello cards
### [S4-06] Usability testing
- **Label:** Sprint 4 | **Priority:** Medium
- **Owner:** Abrarul Karim
- **Requirement ID:** NFR-01
- **Description:** Ask a small group to complete key tasks.
- **Acceptance criteria:** Issues list recorded with fixes.
- **Checklist:**
  - [ ] Prepare tasks
  - [ ] Test with 3-5 people
  - [ ] Record findings
### [S4-07] Regression testing and bug fixes
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** All members
- **Requirement ID:** All
- **Description:** Re-run tests after fixes.
- **Acceptance criteria:** No open critical bugs.
- **Checklist:**
  - [ ] Fix bugs on fix/ branches
  - [ ] Re-run tests
### [S4-08] Documentation, README and final report
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** All members
- **Requirement ID:** CO1, CO2, CO4
- **Description:** Final report, README, evidence from Git and Trello.
- **Acceptance criteria:** Report matches the finished system.
- **Checklist:**
  - [ ] Update README
  - [ ] Final report
  - [ ] Capture GitHub and Trello evidence
### [S4-09] Demonstration and delivery
- **Label:** Sprint 4 | **Priority:** High
- **Owner:** All members
- **Requirement ID:** All
- **Description:** Prepare and rehearse demo.
- **Acceptance criteria:** Demo runs end to end.
- **Checklist:**
  - [ ] Prepare demo script
  - [ ] Rehearse
  - [ ] Final tag/release on GitHub
### [OPT-01] (Optional) Admin panel to manage advice and thresholds
- **Label:** Optional | **Priority:** Low
- **Owner:** Abu Bakar
- **Requirement ID:** Fig. 3, Fig. 4
- **Description:** Shown in architecture and use-case diagrams but not in the FR list. Do only if time allows.
- **Acceptance criteria:** Admin can edit advice_rules and thresholds.
- **Checklist:**
  - [ ] Confirm with teacher
  - [ ] Admin role check
  - [ ] Edit rules UI

## Sprint Backlog
### [S1-01] Refine requirements and build product backlog
- **Label:** Sprint 1 | **Priority:** High
- **Owner:** All members
- **Requirement ID:** All FR/NFR
- **Description:** Review the proposal, confirm scope, and turn every user story into backlog cards.
- **Acceptance criteria:** All 13 user stories mapped to cards with owner and acceptance criteria.
- **Checklist:**
  - [ ] Review US-01 to US-13
  - [ ] Confirm FR-01 to FR-17 and NFR-01 to NFR-11
  - [ ] Create labels and lists on Trello
  - [ ] Agree on Definition of Done
### [S1-02] Set up GitHub repo and Git workflow
- **Label:** Sprint 1 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** NFR-07
- **Description:** Create the central repo with README, src, tests, docs and assets folders, plus branch rules.
- **Acceptance criteria:** Repo exists, main is protected, all members can push feature branches and open PRs.
- **Checklist:**
  - [ ] Create repo and add all members
  - [ ] Add README, .gitignore, folders
  - [ ] Define feature/ and fix/ branch naming
  - [ ] Add PR template
  - [ ] Add /docs/trello folder
### [S1-03] Design system architecture and class structure
- **Label:** Sprint 1 | **Priority:** High
- **Owner:** Abrarul Karim
- **Requirement ID:** NFR-07, NFR-11
- **Description:** Finalize layered architecture and core classes (User, AQIRecord, ForecastStrategy, etc.).
- **Acceptance criteria:** Architecture and class diagram approved by team; interfaces documented.
- **Checklist:**
  - [ ] Finalize 3-layer architecture
  - [ ] Draw class diagram
  - [ ] Define module interfaces
  - [ ] Define ForecastStrategy abstract base
### [S1-04] Create SQLite schema and DatabaseRepository
- **Label:** Sprint 1 | **Priority:** High
- **Owner:** Abu Bakar
- **Requirement ID:** NFR-04, NFR-06
- **Description:** Implement tables users, health_profiles, aqi_readings, diary_entries, advice_rules, thresholds.
- **Acceptance criteria:** Database created from script; CRUD works for every table; parameterised queries only.
- **Checklist:**
  - [ ] Write schema script
  - [ ] Implement DatabaseRepository
  - [ ] Seed advice_rules and thresholds
  - [ ] Test CRUD operations
### [S1-05] Build GUI foundation (PySide6 main window and navigation)
- **Label:** Sprint 1 | **Priority:** High
- **Owner:** Adrita Saiyara
- **Requirement ID:** NFR-01
- **Description:** Main window, navigation menu, base styles, and empty screens for all planned views.
- **Acceptance criteria:** User can navigate between all placeholder screens with clear labels.
- **Checklist:**
  - [ ] Install and test PySide6
  - [ ] Create main window and navigation
  - [ ] Create placeholder screens
  - [ ] Apply consistent theme
### [S1-06] Create wireframes and clickable prototype
- **Label:** Sprint 1 | **Priority:** Medium
- **Owner:** Adrita Saiyara
- **Requirement ID:** NFR-01
- **Description:** Design all screens listed in section 4.2 in a design tool.
- **Acceptance criteria:** Prototype covers dashboard, forecast, advisory, planner, login, profile, diary, summary, settings.
- **Checklist:**
  - [ ] Wireframe dashboard and location screens
  - [ ] Wireframe forecast, advisory, planner
  - [ ] Wireframe login, profile, diary, summary, settings
  - [ ] Share prototype link in README
### [S1-07] Sprint 1 planning, review and retrospective
- **Label:** Sprint 1 | **Priority:** Medium
- **Owner:** All members
- **Requirement ID:** CO4
- **Description:** Run sprint ceremonies and update risk table.
- **Acceptance criteria:** Sprint 1 notes saved in /docs; backlog updated.
- **Checklist:**
  - [ ] Sprint planning
  - [ ] Daily stand-ups
  - [ ] Sprint review
  - [ ] Retrospective
  - [ ] Risk reassessment

## In Progress

## Review/Testing

## Done

_(empty at start, move cards here during sprints)_

_(empty at start, move cards here during sprints)_

_(empty at start, move cards here during sprints)_
