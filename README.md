# Leo Fitness Studio – Member Check-in

Membership tracking and entrance check-in for **LEO FITNESS STUDIO**, Muthialpet, Puducherry.
Built from the MicroSaaS template (`INITIAL.md` → `PRPs/leo-fitness-checkin-prp.md`).

- Members type their ID at the entrance. The entry time is stamped and a full-screen welcome appears.
  - 8–15 days left: **light orange** gentle reminder
  - 0–7 days left: **bright orange** reminder
  - Ended: **red** "subscription ended", and no entry is recorded
- They type it again on the way out: the exit time is stamped.
- Staff: members, plans, renewals with history, today's dashboard, attendance export, backups.
- Fingerprint/face door: adapter interface ready (Phase 2, once the device model is known).

## Two ways it runs

| | Gym laptop (real) | Online demo (for showing the client) |
|---|---|---|
| Internet | **None needed** | Hosted |
| Data | SQLite file in `data/` on the laptop | Sample members, reset nightly |
| Install | `scripts/make-release.ps1` → zip → `install.ps1` | `Dockerfile` with `DEMO_MODE=true` |
| Guide | [docs/INSTALL-GYM-PC.md](docs/INSTALL-GYM-PC.md) | — |

## Development

```powershell
# backend (Python 3.11+, developed on 3.14)
cd backend
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\python -m app.cli create-admin --email you@example.com --name "You" --pin 1234
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000

# frontend (Node 20+)
cd frontend
npm install
npm run dev          # http://localhost:5173 (proxies /api to :8000)
```

Try it with sample data: set `DEMO_MODE=true` and `DATA_DIR` to an empty folder, then start the backend.
Logins and IDs to try appear on the entrance screen.

## Checks

```powershell
cd backend;  .\.venv\Scripts\ruff check app tests; .\.venv\Scripts\mypy app; .\.venv\Scripts\pytest --cov=app
cd frontend; npm run lint; npm run type-check; npx vitest run; npm run build
```

## Where things are

| | |
|---|---|
| The membership rule (15/7 days) | `backend/app/services/membership_status.py` |
| Check-in / check-out logic | `backend/app/services/scan_service.py` |
| Member-facing wording | `backend/app/services/messages.py` |
| Entrance screen | `frontend/src/pages/KioskPage.tsx`, `components/kiosk/` |
| Door adapter (Phase 2) | `backend/app/adapters/door.py` |
| Backups (local + pen drive) | `backend/app/services/backup_service.py` |
