# SANA: local presentation guide

Team: Makhmutova Aminam (Design), Umyrbek Amina (Frontend), Mukametsabyr Dias (Backend).

## Start the complete application

Double-click `Start SANA Demo.cmd` in the project, or the `SANA Demo` desktop shortcut.
Alternatively, run `.venv\Scripts\python.exe main.py --demo` from the project root.

This starts FastAPI, serves the existing frontend, and uses the separate SQLite file `backend/sana_demo.db`. The launcher prints the actual URL and opens it in the browser. It starts at port 8000 and selects another port if a different application occupies it. It reuses a compatible running SANA instance. It does not stop other projects.

Normal personal data uses `Start SANA.cmd` / `main.py` and `backend/sana.db`. The normal launcher makes a SQLite backup before startup. Demo seeding refuses to run against the personal database. The demo toolbar is visible only when the server starts in demo mode.

## Fictional demonstration accounts

Both accounts use the password `SanaDemo2026!`. Use the demo toolbar to switch accounts, or sign in through Profile.

| Account | Email | Prepared data | Main task |
| --- | --- | --- | --- |
| Aigerim | aigerim@example.com | Four recorded periods, 42 daily logs, populated charts and cycle history | Record daily well-being and inspect the cycle |
| Dana | dana@example.com | Active pregnancy, last period 114 days before seeding (16 weeks 2 days at seeding), three historical periods, 35 logs | Inspect pregnancy mode and period safeguards |

All names and health records above are fictional. Dates are relative to the first seed date, so the records are suitable for the presentation. Existing demo records persist on restart. The demo accounts are intentionally accessible through the toolbar; do not enter real personal information in this database.

## Demonstration script

### Aigerim: cycle and daily well-being (Amina)

1. Select Aigerim in the demo toolbar. Show the signed-in name and saved-data status.
2. Open Calendar and History. Distinguish recorded periods from predictions.
3. Open Add Entry for today. Change mood, energy and a short fictional note, then save.
4. Reload the page. Show that the same note remains in Calendar.
5. Open Analytics. Show the populated symptom, mood and energy summary. Switch Russian/Kazakh to demonstrate localization.

### Dana: pregnancy and server enforcement (Amina, then Dias)

1. Select Dana. Home shows pregnancy mode, approximate gestational age and due date. Select Pregnancy in the sidebar or mobile bottom navigation to open its dedicated page, including settings, estimates and weekly information. There is no floating pregnancy shortcut on Home.
2. Open Calendar. The pregnancy notice explains why period predictions and period editing are paused. Daily logging remains available.
3. Open History. Earlier periods remain readable; pregnancy activation does not erase them.
4. Reload, sign out, and sign in again as Dana. The mode comes back from SQLite, rather than relying only on the browser cache.
5. Open `/docs` on the same local server. Use `POST /api/auth/login` with Dana's credentials and authorize with the returned bearer token.
6. A direct `POST /api/periods` while pregnancy is active returns `409` with `pregnancy_mode`. The same guard applies to PATCH and DELETE. Saving a daily log still works.
7. Optional return path: Pregnancy settings -> Return to cycle tracking -> confirmation. Earlier records remain. Forecasting waits for a new period recorded after the return date, avoiding a false delay across the pregnancy gap. To return the prepared demo to its original state, restore `demo-backups/dana-demo-backup.json` through Profile.

### Aigerim: backup and user control (Amina, then Dias)

1. Select Aigerim. Open Profile and download a JSON backup. The export includes the complete diary; the backup endpoint does not apply the normal latest-100-record limit.
2. Click Clear Data and then Cancel. The records remain.
3. Choose `demo-backups/aigerim-demo-backup.json` using Restore from file. The preview gives record counts and asks for confirmation before making changes. Cancel once to show user control.
4. Choose the file again and confirm. Reload and show the restored records.
5. Explain the backend: Pydantic validates the complete document first. SQLite replaces logs, periods and tracking settings in one transaction. Invalid input is rejected before deletion; a database failure rolls the transaction back. Only the current owner is affected.

## Architecture and storage explanation (Dias)

Browser -> FastAPI -> SQLite. Account ownership comes from the checked bearer session, not a user ID supplied by the form. Passwords are salted PBKDF2 hashes. Guest browsers get separate opaque HttpOnly cookies; guest records and pregnancy settings are scoped to that browser identity. Earlier shared guest rows are retained in the original database as legacy records, but are not automatically assigned to a new visitor.

The frontend caches diary data separately for each account, so a failed connection does not show another account's cache. In the local version, failed writes preserve the form and report an error instead of pretending to save. The status distinguishes SQLite storage, a cached copy after a connection failure, and browser-only storage on a static deployment. Preferences and private contact markers remain in browser storage and are included in JSON backups.

Useful files: `backend/database.py` (schema), `backend/tracking.py` (mode ownership), `backend/main.py` (API and guards), `backend/schemas.py` (validation), `backend/guests.py` (guest identity), `frontend/app.js` (forms, status, caches and restore confirmation).

Important API routes: `/api/health`, `/api/auth/login`, `/api/tracking`, `/api/calendar`, `/api/periods`, `/api/logs`, `/api/summary`, `/api/backup`, `/api/backup/restore`.

## Deployment and limitations

Use the local URL printed by the launcher for the defense. GitHub Pages hosts only HTML/CSS/JavaScript and cannot run Python or SQLite. Its guest mode uses browser storage. Ollama chat needs the locally installed Ollama service and a downloaded model; diary, calendar, pregnancy and backups work independently of AI.

Pregnancy dates and cycle predictions are estimates. SANA does not confirm pregnancy or provide medical diagnosis. The personas are fictional design scenarios, not interview results. Functional tests are not clinical validation or a completed usability study.

## Resetting only the fictional demo

Stop the demo server before resetting. Run `.venv\Scripts\python.exe main.py --demo --reset-demo`.
This resets only the two known demo accounts in `sana_demo.db`. The launcher refuses to reset a running demo and never resets `sana.db`.

## Verification

Run `.venv\Scripts\python.exe -m pytest -q` for API checks. Run `node tests/check_tracking.cjs`, `node tests/check_hci_ux.cjs`, `node tests/check_profile_identity.cjs`, and `node tests/check_presentation_ready.cjs` for frontend behavior checks. Tests use isolated temporary databases. Record the actual results of the final verification rather than treating planned tests as completed evidence.

Verified on 29 November 2026: 23 Python tests passed, along with all four Node behavior checks and the JavaScript syntax check. The browser walkthrough verified the pregnancy lock, saving a pregnancy diary entry and reading it after reload, populated Aigerim analytics, canceling data clearing, downloading the complete diary, canceling restoration, completing restoration, and reading the restored logs after reload. The mobile calendar was checked at 390 pixels with no horizontal overflow and no browser console errors. Two fresh server processes read the same saved pregnancy, diary entry and session from SQLite; both rejected a period POST with HTTP 409. These are functional checks, not a usability study or clinical validation.
