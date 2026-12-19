# Baymaxxing — Demonstration Script

Card S4-09 (demonstration and delivery). A timed, end-to-end demo of about
10 minutes, plus a network-failure fallback, a rehearsal checklist, and
the final tag/release steps.

**Before you start**

- Use the machine and database you rehearsed on (see checklist below). The
  app stores data in `baymaxxing.db` in the launch folder; launching from
  a different folder means a fresh, empty database.
- Have a **throwaway account** ready to register live (name, email,
  password you can type in public). The demo ends by deleting it, so never
  use a real account for the last step.
- The **AQI History** screen (S3-11/FR-16) is implemented: press Refresh
  once while online before the demo so the past week is fetched and
  stored, otherwise it shows its empty state.
- Launch (Windows PowerShell, from the repo root; see README for other
  platforms):

  ```powershell
  $env:PYTHONPATH = "src"
  .venv\Scripts\python.exe -m baymaxxing
  ```

  The app always starts as a guest on the Dashboard.

## Timed script (~10 minutes)

Times are cumulative from launch. Say the **bold** point of each step;
everything else is clicking.

### 0:00–1:30 — Guest dashboard (FR-01, FR-02, FR-03)

1. Point out that nobody has logged in: **guests get the public features
   immediately**.
2. On **Dashboard**, show the current AQI, its colour-coded category, the
   pollutant summary, the data timestamp and the source line
   ("Air quality data by Open-Meteo.com (CC BY 4.0), from Copernicus
   Atmosphere Monitoring Service").
3. Open **Locations**, show the **36 predefined locations grouped by
   division**, pick a different city, return to **Dashboard** and show the
   values update for the new selection. Pick the city you will use for the
   rest of the demo (one with stored history on this machine, if the ML
   forecast is to appear).

### 1:30–3:00 — Forecast (FR-05, FR-06)

1. Open **Forecast**. Show the **24-hour chart/timeline** with timestamps.
2. Read the **method/source label** aloud and explain the selector:
   ML when enough stored history exists, otherwise the provider forecast,
   otherwise the statistical baseline — and an explicit unavailable notice
   rather than invented values if none can run. Whatever label is shown
   is the honest one for this machine; do not claim "ML" if it says
   otherwise.
3. Mention the limitations note: modelled provider data, accuracy judged
   on held-out data only (`docs/ml-model.md`).

### 3:00–4:00 — Health advisory in Bangla (FR-07)

1. Open **Health Advisory** and show the general advice for the current
   category, including the non-diagnostic disclaimer.
2. Click the **বাংলা** language button in the header. Show the advisory
   (and navigation) in Bangla. **Advice is available in Bangla and
   English**; guests see the General profile.

### 4:00–4:45 — Safe-time planner (FR-09)

1. Open **Safe-time Planner**. Show the **comparatively lower-AQI periods**
   taken from the same forecast, and the note that conditions may change.
2. Switch back to English with the **EN** header button before continuing
   (or stay in Bangla if the audience prefers — decide in rehearsal).

### 4:45–6:00 — Register and health profile (FR-10, FR-11)

1. Open **Login / Register**, choose the **Register** tab, and register
   the throwaway account. Note: **passwords are stored only as salted
   scrypt hashes**, never plaintext.
2. Open **Health Profile**, choose a sensitive profile (e.g. Asthma or
   respiratory), click **Save profile**. Note the profile is voluntary
   and deletable (**Delete profile** button).
3. Reopen **Health Advisory** briefly: the advice is now
   **profile-adjusted** (sensitive profiles are warned from a lower AQI
   than the general profile).

### 6:00–6:45 — Save a location (FR-14)

1. Open **Locations**, select a location, click **Save selected
   location**. Show it under **Saved locations**.
2. Point out this needed login — as a guest the same screen says
   "Log in to save preferred locations." Private features are enforced in
   the services, not just hidden.

### 6:45–8:15 — Exposure diary and summary (FR-12, FR-13)

1. Open **Exposure Diary**. Add a record: date (today), duration,
   activity, location; click **Add record**. Show it in **Your records**.
2. Select it and click **Edit selected**, change the duration, click
   **Save changes** — full CRUD, with validation rejecting invalid input.
3. Open **Exposure Summary** and show the **daily and weekly summary**
   updating from the diary entry. (On an empty diary this screen shows an
   empty-state message instead.)

### 8:15–9:00 — Language persistence (FR-15)

1. Open **Settings** and switch the language there (English/Bangla
   buttons), showing the UI change.
2. State that the choice is **persisted across restarts** — if time
   allows, close and relaunch the app to prove it, then log back in with
   the throwaway account. Only do the relaunch if you rehearsed it;
   otherwise state it and move on.

### 9:00–10:00 — Delete the throwaway account (FR-17) and close

1. In **Settings**, click **Delete account and personal records**.
2. In the confirmation dialog, enter the throwaway password and confirm
   with **Delete account**. A wrong password deletes nothing.
3. Show the app back in guest state: profile, diary and saved locations
   are gone with the account. **Deletion is confirmed and complete.**
4. Close with the honest status line: 16 of 17 functional requirements
   done; the historical AQI chart (FR-16) is the remaining one, usability
   testing (S4-06) was not carried out, and the admin panel (OPT-01) is
   optional pending teacher confirmation. Point to
   `docs/final-report.md` for the traceability table and
   `docs/testing/test-results.md` for TC-01…TC-16 results.

## Network-failure fallback

If the venue network or the Open-Meteo API is down, do not debug live.
The app is designed for this (S2-02/FR-04); demonstrate that instead:

1. **Dashboard** will show the last saved reading marked stale, or an
   unavailable state — say explicitly: "no fabricated values; the app
   stays usable on timeout." That is a feature, not a failure.
2. **Forecast** falls back through the selector: with stored history the
   statistical baseline (or ML) can still produce a labelled forecast
   offline; if nothing can run, the unavailable notice is the correct
   behaviour to show.
3. Everything account-side is local SQLite and unaffected: registration,
   profile, saved locations, diary, summaries, language and account
   deletion all work offline. Run the script from step 4:45 onwards as
   planned.
4. To make the fallback look good, rehearse once with Wi-Fi off on the
   demo machine, and make sure the demo database already contains saved
   readings for the chosen city (open the dashboard for that city while
   online before the demo).

## Rehearsal checklist

- [ ] Demo machine set up from the README commands; app launches with
      `$env:PYTHONPATH = "src"` and `.venv\Scripts\python.exe -m baymaxxing`
      (or the platform equivalent).
- [ ] Full test suite run on the demo machine:
      `.venv\Scripts\python.exe -m pytest` with `PYTHONPATH=src`
      (230 passed with all requirements installed).
- [ ] Demo database prepared: launch from the same folder every time;
      dashboard opened online for the demo city so readings are stored;
      if the ML label is wanted, enough stored history (≥50 samples) and
      scikit-learn installed — verified by seeing the label in rehearsal,
      not assumed.
- [ ] Throwaway account details chosen and registration/deletion rehearsed
      end to end, including the wrong-password case.
- [ ] Whole script run once against the clock; cuts decided if it runs
      over 10 minutes (first candidates: the relaunch in 8:15–9:00 and
      the advisory revisit in 4:45–6:00).
- [ ] Offline run rehearsed (Wi-Fi off) using the fallback above.
- [ ] Language decision made: which parts are shown in Bangla, and the
      switch back rehearsed.
- [ ] Answers ready for the known gaps: no usability testing (S4-06),
      S4-02 test card still open, OPT-01 excluded, modelled (not
      sensor) data, approximate city-centre coordinates, advisory
      thresholds 101/151 as an assumption.
- [ ] Backup: screenshots or a screen recording of a successful run, in
      case the machine itself fails. (Team to capture; none are in the
      repo yet.)

## Final tag and release (after merge — team's steps)

These steps are for the team to do once the integration/documentation PR
has merged into `dev`; they are not done by this document.

1. Open a PR from `dev` into `main` and merge it, so `main` matches the
   finished system (currently `main` lags at the S4 merge — see
   `docs/final-report.md` §6). Resolve conflicts in favour of `dev`
   content; do not force-push.
2. On the merged `main`, run the test suite once more and record the
   result (expected: 230 passed with requirements installed).
3. Create the final tag on `main`, e.g. `v1.0.0`, and push it:

   ```powershell
   git checkout main
   git pull
   git tag -a v1.0.0 -m "Baymaxxing final delivery"
   git push origin v1.0.0
   ```

4. Create a GitHub Release from that tag
   (<https://github.com/adrita909/Baymaxxing/releases>) summarising:
   features delivered, the honest not-done list (S4-02 test card,
   S4-06 usability testing, OPT-01), test baseline, and links to the
   README, final report and test results.
5. Update the Trello board (<https://trello.com/b/dUVBLHyk>): move
   delivered cards to Done, leave S4-02/S4-06/OPT-01 visibly
   open with a comment, and attach the release link as evidence.
