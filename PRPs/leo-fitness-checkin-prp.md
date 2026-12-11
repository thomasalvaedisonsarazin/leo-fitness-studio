# PRP: Leo Fitness Studio – Member Check-in

> Implementation blueprint for parallel agent execution. Source: `INITIAL.md`.

---

## METADATA

| Field | Value |
|-------|-------|
| **Product** | Leo Fitness Studio – Member Check-in |
| **Client** | LEO FITNESS STUDIO, Muthialpet, Puducherry |
| **Type** | Single-tenant internal app (entrance kiosk + staff panel) |
| **Version** | 1.0 (Phase 1, offline build) |
| **Created** | 2026-12-11 |
| **Complexity** | Medium |
| **Target machine** | One Windows 10/11 PC at the gym, **no internet required** |

---

## PRODUCT OVERVIEW

**Description:** A member types their membership ID on the entrance screen. The app records
the entry time, shows an animated welcome popup, and warns them in light orange (8–15 days
left) or bright orange (0–7 days left) when their membership is ending. Expired members see
"subscription ended" and are not let in. Typing the ID again on the way out records the exit
time. Staff manage members, plans and renewals and see who is in the gym right now.

**Value Proposition:** Replaces the paper register. Renewals are no longer missed, because
every member is reminded at the door for two weeks before expiry. Expired members can't slip
in. The owner gets real attendance data.

**MVP Scope (this PRP = Phase 1):**
- [ ] Staff/admin login
- [ ] Members, plans, renewals with full history
- [ ] Kiosk check-in / check-out with time stamps and the status popup
- [ ] Dashboard (inside now, due soon, expired) and attendance report with CSV export
- [ ] Auto check-out of forgotten visits
- [ ] One-click Windows launcher + daily local backup
- [ ] Biometric **adapter interface + mock only** (real device in Phase 2)

**Out of scope:** payments, WhatsApp/SMS, real biometric device driver, cloud hosting, Google OAuth.

---

## OFFLINE-FIRST DECISIONS (override template defaults)

| Template default | This project | Why |
|---|---|---|
| PostgreSQL | **SQLite** file `data/leo.db` (WAL mode, `foreign_keys=ON`) | Nothing to install or administer on the gym PC. One file is easy to back up. |
| Docker deploy | **Native Windows run**: Python venv + built frontend, started by `start-leo.bat` | Docker Desktop is heavy and fragile on a front-desk PC. Docker stays optional for dev. |
| Separate frontend server | **FastAPI serves `frontend/dist`** as static files, with a SPA fallback to `index.html` | One process, one port (`http://localhost:8000`). |
| Google OAuth | **Removed** | Needs internet. Staff use email + password. |
| CDN fonts/assets | **All bundled locally** (logo in `frontend/src/assets`, fonts via `@fontsource/*` npm packages) | Must render with no internet. |
| Cron / external scheduler | **APScheduler inside the app** + a **startup catch-up** | The PC may be switched off at 9 PM. On startup the app closes any visits left open from earlier days. |
| GitHub Actions deploy | CI runs lint + tests only | There is no server to deploy to yet. |

**Portability rule (so we can move to PostgreSQL later):** use only portable SQLAlchemy types.
Store all datetimes as **UTC** through a `UTCDateTime` TypeDecorator (SQLite has no timezone
support); convert to `Asia/Kolkata` only at the API/UI edge. Run Alembic with
`render_as_batch=True` (needed for SQLite ALTER). No raw SQL.

### ONE LAPTOP, NO WI-FI, NO INTERNET (client constraint, 2026-12-11)

The client has a single laptop at the entrance and no network of any kind. It is both the
member kiosk and the staff computer. Consequences:

- **Bind `127.0.0.1` only.** No LAN or tablet mode in Phase 1.
- **Kiosk lock:** the laptop sits in kiosk mode (full-screen `/kiosk`) during opening hours.
  Members must not be able to reach staff pages:
  - staff open the panel with a hidden gesture (**Ctrl+Shift+L**, or tap the logo 5 times),
    then enter a **4–6 digit staff PIN** (hashed, per user; `User.pin_hash`). This gives a
    short-lived staff session (auto-locks back to the kiosk after 5 min idle).
  - the kiosk device token is set up automatically on first run (no manual pasting): `setup.ps1`
    creates a "Front Desk Laptop" KioskDevice.
  - The Chrome/Edge `--kiosk` shortcut hides the address bar; `docs/INSTALL-GYM-PC.md` explains
    how to exit it (Alt+F4) for staff only.
- **Laptop power:** the install guide sets "never sleep when plugged in", "lid close = do
  nothing", and Windows Update active hours outside 6 AM–9 PM. The app starts automatically
  at login (Startup-folder shortcut to `start-leo.bat`, then the kiosk browser).
  A battery gives some protection during power cuts.
- **Clock check:** with no internet the laptop clock can't sync, and every time stamp depends
  on it. The dashboard shows the laptop's current date/time prominently, and staff confirm it
  is correct once a day ("Clock OK" button, logged). It warns if the clock ever goes backwards
  (time earlier than the latest recorded visit).
- **Backups off the laptop:** the daily backup also copies to a **USB pen drive** when one is
  plugged in (any drive with a `LEO-BACKUP` folder). The dashboard shows "Last USB backup:
  N days ago" and turns orange after 7 days. If this laptop is lost or broken, the USB copy is
  the only copy left. Restore: `python -m app.cli restore <file>`.
- **Biometric door (Phase 2):** must connect to the laptop by **Ethernet cable directly** (or
  through a small offline switch) or by USB. No Wi-Fi or cloud. Confirm when choosing the device.

---

## TECH STACK

| Layer | Technology | Skill Reference |
|-------|------------|-----------------|
| Backend | FastAPI + Python 3.11+ (developed on 3.14) | skills/BACKEND.md |
| Frontend | React + TypeScript + Vite | skills/FRONTEND.md |
| Database | SQLite + SQLAlchemy 2.x + Alembic | skills/DATABASE.md |
| Auth | JWT (access + refresh) + bcrypt; kiosk device tokens (hashed) | skills/BACKEND.md |
| UI | Tailwind CSS + Framer Motion | skills/FRONTEND.md |
| Jobs | APScheduler (in-process) | — |
| Testing | pytest + pytest-cov + freezegun · Vitest + React Testing Library | skills/TESTING.md |
| Run/Ship | `start-leo.bat`, `scripts/build.ps1`; optional Dockerfile for dev | skills/DEPLOYMENT.md |

---

## CORE RULE: MEMBERSHIP STATUS (single source of truth)

`backend/app/services/membership_status.py`

```python
class Status(StrEnum):
    ACTIVE = "ACTIVE"; DUE_SOON = "DUE_SOON"; DUE_URGENT = "DUE_URGENT"
    EXPIRED = "EXPIRED"; FROZEN = "FROZEN"; INACTIVE = "INACTIVE"; NO_PLAN = "NO_PLAN"

def membership_status(member: Member, current_end: date | None, today: date,
                      soon_days: int = 15, urgent_days: int = 7) -> StatusResult: ...
```

Evaluation order:
1. `member.status == inactive` → INACTIVE (deny)
2. `member.status == frozen` → FROZEN (deny)
3. no membership → NO_PLAN (deny)
4. `days_left = (current_end - today).days`. The end date is **inclusive**.
   - `days_left < 0` → EXPIRED (deny)
   - `days_left <= urgent_days` (0–7) → DUE_URGENT (allow, bright orange)
   - `days_left <= soon_days` (8–15) → DUE_SOON (allow, light orange)
   - else → ACTIVE (allow, green)

`StatusResult` = `{status, allowed, days_left, end_date, colour, title, message}`. Messages
come from one place (`status_messages.py`), so the kiosk, door and admin UI always agree.
`today` is always `datetime.now(ZoneInfo("Asia/Kolkata")).date()`, taken from an injectable
clock so tests can freeze it.

| Status | Colour token | Hex | Text colour |
|---|---|---|---|
| ACTIVE | `status-active` | `#16A34A` | white |
| DUE_SOON | `status-soon` | `#FDBA74` | `#431407` (dark) |
| DUE_URGENT | `status-urgent` | `#F97316` | `#1C0A00` (dark; white fails contrast on this orange) |
| EXPIRED / FROZEN / INACTIVE / NO_PLAN / NOT_FOUND | `status-denied` | `#DC2626` | white |

**Required boundary tests:** days_left = 16, 15, 8, 7, 1, 0, -1, plus frozen, inactive,
no plan, and custom thresholds read from Settings.

---

## DATABASE MODELS

All tables have `id` (int PK), `created_at`, `updated_at` (UTC) unless noted.

### User
- email (unique), hashed_password, full_name, role (`admin` | `staff`), is_active, last_login_at

### RefreshToken
- user_id (FK), token_hash (unique), expires_at, revoked_at (nullable)

### Member
- member_code (unique, indexed, uppercase; auto `LEO0001` sequence, or entered manually)
- full_name, phone (indexed), email (nullable), gender (nullable), date_of_birth (nullable)
- photo_path (nullable; file stored under `data/photos/`, served by the API)
- status (`active` | `frozen` | `inactive`), biometric_user_id (nullable, unique), notes
- **current_end_date** (date, nullable, indexed). Denormalised cache of the latest
  `Membership.end_date`, updated in the same transaction as every renewal/edit/delete of a
  Membership. Lets the dashboard query "due in ≤ 15 days" with one indexed range query.

### Plan
- name (unique), duration_days (>0), price_inr (int, nullable), is_active

### Membership (one row per purchase/renewal, never overwritten)
- member_id (FK, indexed), plan_id (FK), start_date, end_date
- amount_paid_inr (nullable), payment_note (nullable), created_by (FK User)
- Renewal start = `max(today, current_end + 1 day)`; end = `start + duration_days - 1`
  (inclusive). Staff may override both dates.

### Visit
- member_id (FK, indexed), check_in_at (UTC, indexed), check_out_at (nullable)
- check_in_source / check_out_source (`kiosk` | `biometric` | `staff` | `auto`)
- status_at_entry, days_left_at_entry
- Index `(member_id, check_out_at)` to find the open visit quickly.

### AccessAttempt (audit log of every scan)
- member_code_entered, member_id (nullable FK), result (`check_in` | `check_out` | `denied` |
  `duplicate`), reason (status or `NOT_FOUND`), source, device_id (nullable), created_at

### KioskDevice
- name, token_hash (unique, SHA-256 of a 32-byte random token; plain token shown once),
  is_active, last_seen_at

### AccessDevice (biometric; schema only in Phase 1)
- name, vendor, model, address, direction (`in` | `out` | `both`), is_active, last_seen_at

### Setting (key/value singleton rows)
- gym_name, soon_days (15), urgent_days (7), auto_checkout_time ("21:00"),
  duplicate_window_seconds (120), popup_seconds (4), member_code_prefix ("LEO")

---

## MODULES

### Module 1: Authentication (staff only)
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /auth/login | Email + password → access (30 min) + refresh (7 days) |
| POST | /auth/refresh | Rotate refresh token |
| POST | /auth/logout | Revoke refresh token |
| GET | /auth/me | Current user |
| GET/POST/PUT | /api/users | Admin: manage staff accounts |

- No public register. CLI: `python -m app.cli create-admin --email ... --name ...`.
- Login rate limit: 5 attempts/min per IP (in-memory limiter is fine for a single process).

| Route | Page | Components |
|-------|------|------------|
| /login | LoginPage | LoginForm (Leo logo, dark theme) |
| /profile | ProfilePage | ChangePasswordForm |
| /admin/staff | StaffPage | StaffTable, StaffFormModal |

---

### Module 2: Members, Plans & Renewals
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/members?search=&status=&page= | Search by name/code/phone; filter by computed status |
| POST | /api/members | Create (optional first plan in the same request) |
| GET | /api/members/{id} | Detail + status + membership history + last 20 visits |
| PUT | /api/members/{id} | Update (incl. freeze/unfreeze) |
| DELETE | /api/members/{id} | Soft delete → `inactive` (admin) |
| POST | /api/members/{id}/photo | Upload photo (jpg/png ≤ 2 MB, resized to 400 px) |
| POST | /api/members/{id}/renew | `{plan_id, start_date?, amount_paid_inr?, payment_note?}` |
| PUT/DELETE | /api/memberships/{id} | Correct a mistaken renewal (admin) |
| GET/POST/PUT | /api/plans | Plans (write = admin) |

Seed plans (editable; prices TBC with the client): 1 Month (30 d), 3 Months (90 d),
6 Months (180 d), 12 Months (365 d), 60-Day Challenge (60 d).

| Route | Page | Components |
|-------|------|------------|
| /members | MembersPage | SearchBar, StatusFilterChips, MembersTable, StatusBadge |
| /members/new | MemberCreatePage | MemberForm, PlanPicker |
| /members/:id | MemberDetailPage | StatusCard, RenewModal, MembershipHistory, VisitList |
| /members/:id/edit | MemberEditPage | MemberForm, PhotoUpload |
| /plans | PlansPage | PlansTable, PlanFormModal |

---

### Module 3: Kiosk Check-in / Check-out
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | /api/kiosk/scan | `X-Kiosk-Token` | `{member_code}` → scan result |
| GET | /api/kiosk/config | `X-Kiosk-Token` | gym name, logo, popup seconds |
| GET/POST/DELETE | /api/kiosk-devices | admin JWT | Create device (returns token once), revoke |

**`scan_service.scan(code, source, now)`**. One DB transaction, shared with the future
biometric path:
1. Normalise the code (trim, uppercase). Not found → log `denied/NOT_FOUND` → 404-style payload.
2. Look up the open visit (`check_out_at IS NULL`) for the member:
   - opened < `duplicate_window_seconds` ago → `duplicate` ("You're already checked in, {name}").
   - opened **today (IST)** → close it → `check_out` ("Goodbye {name}! You trained {h}h {m}m").
   - opened before today → auto-close it at that day's auto-checkout time, then continue to step 3.
3. Evaluate `membership_status`. Not allowed → log `denied/<status>` and return the red payload
   (no Visit is created). Allowed → create a Visit and return `check_in` with the status payload.

Response:
```json
{ "result": "check_in", "member": {"name": "...", "code": "LEO0012", "photo_url": "..."},
  "status": "DUE_SOON", "days_left": 12, "end_date": "2026-12-23",
  "colour": "status-soon", "title": "Welcome back, Ravi!",
  "message": "Your membership ends on 23 Dec 2026 (12 days left). Please renew at the front desk.",
  "time": "2026-12-11T06:42:10+05:30" }
```
Kiosk rate limit: 30 scans/min per device.

| Route | Page | Components |
|-------|------|------------|
| /kiosk | KioskPage | KioskHeader (logo, live IST clock), CodeInput (big on-screen keypad + physical keyboard / USB card-reader support), ResultPopup (Framer Motion scale/fade, colour by status, auto-dismiss after `popup_seconds`, tap to dismiss), KioskSetup (first run: paste device token → localStorage) |

Kiosk UX rules: dark full-screen layout, touch targets ≥ 64 px, input refocuses after every
popup, Enter key submits, offline-safe (no external requests), shows "Kiosk not set up"
if there is no token. Launch tip: `chrome --kiosk http://localhost:8000/kiosk`.

---

### Module 4: Biometric Door (Phase 1 = interface + mock only)
**Agents:** BACKEND-AGENT

```python
class DoorAdapter(Protocol):
    def enable_user(self, device: AccessDevice, member: Member, valid_until: date) -> None: ...
    def disable_user(self, device: AccessDevice, member: Member) -> None: ...
    def parse_event(self, payload: bytes, headers: Mapping[str, str]) -> DoorEvent: ...
```
- `MockDoorAdapter` records calls in memory (for tests).
- `access_sync.sync_member(member)` is called after renew / freeze / unfreeze / delete, and
  by the nightly job. It enables live members until `current_end_date` and disables the rest.
- `POST /api/devices/{id}/events` → `parse_event` → `scan_service.scan(..., source="biometric")`.
- `/devices` admin page: listed as "Coming soon" with the device list (CRUD only).

---

### Module 5: Dashboard, Attendance & Settings
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/dashboard | counts + lists: inside_now, today_checkins, due_urgent, due_soon, expired_last_30d, denied_today |
| POST | /api/visits/{id}/checkout | Staff manual check-out |
| GET | /api/visits?from=&to=&member_id=&page= | Attendance |
| GET | /api/visits/export.csv?from=&to= | CSV (IST times, Excel-friendly UTF-8 BOM) |
| GET | /api/access-attempts?date= | Denied/duplicate log |
| GET/PUT | /api/settings | Settings (write = admin) |
| GET | /api/backup/download | Admin: download a consistent DB snapshot |
| GET | /health | `{status, db, version}` |

| Route | Page | Components |
|-------|------|------------|
| /dashboard | DashboardPage | StatTiles, InsideNowList (+check-out button), DueList (light/bright orange, `tel:` links), ExpiredList, DeniedTodayList; refreshes every 30 s |
| /attendance | AttendancePage | DateRangePicker, VisitsTable, ExportCsvButton |
| /settings | SettingsPage | GymSettingsForm, ThresholdsForm, KioskDevicesPanel, BackupPanel |
| /devices | DevicesPage | AccessDeviceTable ("Phase 2" banner) |

Layout: AppShell with a sidebar (Dashboard, Members, Attendance, Plans, Settings, Staff,
Devices), plus a top-bar "Open Kiosk" button. Brand: Leo logo; bold uppercase headings
(Oswald via `@fontsource/oswald`), Inter for body text; dark slate surfaces. Primary accent
sampled from the logo (fallback `#EAB308` gold) until the client confirms colours.

---

## BACKGROUND JOBS (APScheduler, Asia/Kolkata)

| Job | When | What |
|---|---|---|
| auto_checkout | daily at `auto_checkout_time` (21:00) **and on startup** | Close every open visit from before now/today: `check_out_at` = that day's auto-checkout time, `source=auto` |
| daily_backup | daily 22:00 **and on startup if none today** | SQLite online backup API → `backups/leo-YYYY-MM-DD.db`; keep the latest 30 |
| access_sync | daily 00:05 | `sync_member` for members whose status changed (mock in Phase 1) |

---

## PROJECT STRUCTURE

```
Leo_Fitness_Studio/
├── backend/
│   ├── app/
│   │   ├── main.py            # app factory, routers, static SPA mount, scheduler start
│   │   ├── config.py          # pydantic-settings; DATA_DIR, DB path, SECRET_KEY, HOST, PORT
│   │   ├── database.py        # engine (WAL, foreign_keys pragma), SessionLocal, Base
│   │   ├── clock.py           # injectable now()/today() in IST
│   │   ├── models/ schemas/ routers/ services/ auth/ jobs/ adapters/
│   │   └── cli.py             # create-admin, seed-plans, reset-password
│   ├── alembic/ (render_as_batch=True)
│   ├── tests/
│   └── pyproject.toml         # ruff, mypy, pytest config
├── frontend/
│   └── src/ components/ pages/ hooks/ services/ context/ types/ assets/logo.png
├── data/                      # created at runtime: leo.db, photos/ (git-ignored)
├── backups/                   # git-ignored
├── scripts/
│   ├── setup.ps1              # venv, pip install, npm ci, build, alembic upgrade, create-admin prompt
│   └── build.ps1              # npm run build → copies dist for FastAPI
├── start-leo.bat              # activate venv, run uvicorn, open browser
├── .env.example
└── docs/INSTALL-GYM-PC.md     # step-by-step for the gym PC (+ auto-start on login, kiosk Chrome shortcut)
```

---

## PHASE EXECUTION PLAN

**Phase 1: Foundation (parallel)**
- DATABASE-AGENT: all models, `UTCDateTime`, database.py (SQLite pragmas), Alembic initial migration, seed plans + settings
- BACKEND-AGENT: config, app factory, clock, error handlers, `/health`, static SPA serving, CLI skeleton
- FRONTEND-AGENT: Vite + TS + Tailwind + Framer Motion, design tokens (status colours, fonts), AppShell, router, API client with token refresh, local logo
- DEVOPS-AGENT: `.env.example`, `.gitignore` (data/, backups/, .env), `scripts/setup.ps1`, `build.ps1`, `start-leo.bat`, CI workflow (lint + tests), optional dev Dockerfile

**Validation Gate 1:** `pip install -e backend[dev]` · `alembic upgrade head` (creates data/leo.db) · `npm ci` · `npm run build`

**Phase 2: Modules (backend + frontend in parallel per module)**
1. Auth: endpoints + Login/Profile/Staff pages
2. **Membership status service + tests first (TDD)**, then Members/Plans/Renewals
3. Kiosk: scan service (TDD), kiosk devices, KioskPage + ResultPopup
4. Dashboard/Attendance/Settings + jobs (auto-checkout, backup)
5. Door adapter interface + mock + sync hooks

**Validation Gate 2:** `ruff check backend/` · `mypy backend/app` · `npm run lint` · `npm run type-check`

**Phase 3: Quality (parallel)**
- TEST-AGENT: boundary tests, scan toggle/duplicate/auto-close tests (freezegun), API tests, RTL tests for ResultPopup colours and KioskPage flow; ≥ 80% coverage
- REVIEW-AGENT: security (kiosk token scope, rate limits, password hashing, path traversal on photos, CSV injection: prefix `=+-@` cells with `'`), offline check (no external URLs in the build)
- Write `docs/INSTALL-GYM-PC.md`

**Final Validation:** fresh clone → `scripts/setup.ps1` → `start-leo.bat` → browser opens →
create kiosk device → scan a live, a due-soon, a due-urgent and an expired member → check out →
dashboard and CSV correct, **with Wi-Fi switched off**.

---

## VALIDATION GATES

| Gate | Commands |
|------|----------|
| 1 | `alembic upgrade head`, `npm ci`, `npm run build` |
| 2 | `ruff check backend/`, `mypy backend/app`, `npm run lint`, `npm run type-check` |
| 3 | `pytest --cov=app --cov-fail-under=80`, `npm test -- --run` |
| Final | `start-leo.bat` → `curl http://localhost:8000/health` → manual kiosk walkthrough offline |

---

## ACCEPTANCE CRITERIA

- [ ] Live ID → Visit created with an IST time stamp + welcome popup
- [ ] Same ID again (after 2 min) → check-out stamped with the duration shown; within 2 min → "already checked in"
- [ ] 8–15 days left → light orange reminder; 0–7 → bright orange; < 0 → "subscription ended", no Visit
- [ ] Frozen / inactive / unknown / no-plan → denied and logged in AccessAttempt
- [ ] Renewing an expired member allows entry immediately; renewing early extends from the current end date
- [ ] Open visits from earlier days are auto-closed, including after the PC was off overnight
- [ ] Kiosk endpoints reject a missing/revoked token; the kiosk cannot reach staff endpoints
- [ ] App works with no internet (no external network requests)
- [ ] Daily backup file created; copied to a USB drive with a `LEO-BACKUP` folder when one is present; dashboard warns after 7 days without a USB backup
- [ ] From the kiosk screen, staff pages are reachable only with Ctrl+Shift+L (or 5 logo taps) + a valid staff PIN; 5 min idle → back to the kiosk
- [ ] Dashboard shows the laptop date/time; a warning appears if the clock goes backwards
- [ ] Door adapter + mock: expired member → `disable_user` called
- [ ] ≥ 80% backend coverage; lint + type-check clean

---

## ENVIRONMENT VARIABLES

```env
LEO_DATA_DIR=./data                 # leo.db and photos/ live here
DATABASE_URL=sqlite:///./data/leo.db  # later: postgresql+psycopg://user:pass@host:5432/leo
SECRET_KEY=<generated by setup.ps1>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
TIMEZONE=Asia/Kolkata
HOST=127.0.0.1                      # single laptop, no network: always localhost
USB_BACKUP_MARKER=LEO-BACKUP        # folder name that marks a USB backup drive
STAFF_IDLE_LOCK_MINUTES=5
PORT=8000
BACKUP_DIR=./backups
BACKUP_KEEP=30
```

---

## OPEN ITEMS (do not block Phase 1)

1. Biometric device make/model → Phase 2 adapter
2. Existing member ID numbering → supported either way (manual or auto `LEO0001`)
3. Brand colours → placeholder accent until confirmed
4. Plan prices → seeded as blank, editable in /plans
5. Final hosting (stay on the PC vs cloud) → the SQLite→PostgreSQL path is kept open by the portability rule

---

## NEXT STEP

```
/execute-prp PRPs/leo-fitness-checkin-prp.md
```
