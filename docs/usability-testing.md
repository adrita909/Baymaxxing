# Usability testing (S4-06)

## Goal

Check that a small group of users (3-5 people) can complete the key
Baymaxxing tasks without help, and record issues with fixes.

## Tasks given to each participant

1. As a guest, find the current AQI for Dhaka on the Dashboard.
2. Change the location to another division and area.
3. Open the Forecast, load it, and say which method/source produced it.
4. Open the Safe-time Planner and name a comparatively safer time.
5. Open Health Advisory, set AQI 180, and read the advice.
6. Switch the app language to Bangla, then back to English.
7. Register an account and save a health profile.
8. Add an exposure diary record and find it in the Summary.
9. Open AQI History and say the average AQI shown.
10. Log out and continue as guest.

Success means the participant finishes the task without the tester
pointing at the control. Record time, errors and comments per task.

## Record sheet (fill in per participant)

| Participant | Tasks passed /10 | Main difficulties | Comments |
|---|---|---|---|
| P1 |  |  |  |
| P2 |  |  |  |
| P3 |  |  |  |
| P4 |  |  |  |
| P5 |  |  |  |

Do not write results here that were not observed. Fill the table
only from real sessions.

## Internal heuristic walkthrough (before participant sessions)

The team walked through the tasks above on the dev build and found:

| # | Issue | Severity | Fix |
|---|---|---|---|
| 1 | Diary, Profile, Summary and Dashboard headings stayed in English after switching to Bangla, while the sidebar changed. | Medium | Fixed in this card: those headings now follow the Bangla/English choice. |
| 2 | Forecast, Planner and History need a manual Refresh press before data appears. | Low | Subtitles already say to press Refresh; kept manual so the app does not fetch network data unexpectedly. Re-check with participants. |
| 3 | Guest clicking a private screen (Diary/Summary/Profile) is sent to Login. | Low | Dialog explains login is required and guests can keep using public features; kept. |
| 4 | Advisory screen has both a language dropdown and the global language switch. | Low | Global switch now syncs the dropdown (S3-10); kept both so advice language can differ if wanted. |
| 5 | Planner wording could be read as a safety guarantee. | Medium | Limitations note already states lower AQI does not guarantee safety; kept prominent. |

## Findings from participant sessions

To be completed after the 3-5 sessions: list each issue, how many
participants hit it, severity, and the fix or Trello bug card created.
