# INITIAL.md - Leo Fitness Studio: Membership & Access Tracker

> Run `/generate-prp INITIAL.md` next.

---

## CLIENT

| | |
|---|---|
| Business | LEO FITNESS STUDIO ("Leo Gym") |
| Address | 347 First floor, M.G Road (near Muthialpet Clock Tower), Muthialpet, Puducherry 605003 |
| Phone | 9655500230 / 9943219996 |
| Hours | 6:30 AM – 12:00 PM, 5:00 PM – 9:00 PM |
| Website | https://leofitnessstudio.com/ |
| Instagram | https://www.instagram.com/leofitnessstudiopy |
| Google profile | https://share.google/evXyhytBrezPuv6bP |
| Logo | https://leofitnessstudio.com/wp-content/uploads/2024/01/logo-1.png |
| Tone | Bold, all-caps, high energy ("TRANSFORM YOUR BODY | TRANSFORM YOUR LIFE!", "Sweat Today, Shine Tomorrow") |
| Timezone | Asia/Kolkata (IST); all timestamps are stored in UTC and shown in IST |

---

## PRODUCT

**Name:** Leo Fitness Studio – Member Check-in

**Description:** Front-desk membership tracking for a single gym. A member types their
membership ID on an entrance kiosk (tablet or PC). The system time-stamps the entry, shows
a full-screen welcome popup, and warns them when their membership is about to end. When
they type the ID again on the way out, it stamps the exit. Staff manage members and
renewals and see who is in the gym right now. Fingerprint/face doors open only for members
whose membership is live.

**Type:** Single-tenant internal web app (kiosk + admin panel)

**Users:**
- **Member** — never logs in. Only uses the kiosk screen.
- **Staff** (front desk) — logs in; adds members, renews them, views attendance.
- **Owner/Admin** — everything staff can do, plus staff accounts, settings and reports.

---

## TECH STACK

| Layer | Choice |
|-------|--------|
| Backend | FastAPI + Python 3.11 |
| Frontend | React + TypeScript + Vite |
| Database | **SQLite file on the gym PC** (offline-first; decided 2026-12-11) via SQLAlchemy + Alembic, written portably so it can move to PostgreSQL later |
| Deployment | **Runs fully offline on one Windows PC.** FastAPI serves the built React app. No internet, CDN or Docker needed at the gym. Cloud hosting to be decided with the client later. |
| Auth | JWT (email + password) for staff/admin. Google OAuth not needed. Kiosk uses a device token. |
| UI | Tailwind + Framer Motion (welcome popup animation) |
| Payments | None for now (Phase 3: add later, likely Razorpay for India) |

---

## MEMBERSHIP STATUS RULES (the core logic)

`days_left = end_date - today (IST)`. The membership is **live through its end date**
(end date inclusive).

| days_left | Status | Kiosk popup | Door |
|-----------|--------|-------------|------|
| > 15 | `ACTIVE` | Green/brand welcome: "Welcome back, {name}!" | Allow |
| 8 – 15 | `DUE_SOON` | Welcome + **light orange** gentle reminder: "Your membership ends on {date} ({n} days left). Please renew at the front desk." | Allow |
| 0 – 7 | `DUE_URGENT` | Welcome + **bright orange** reminder: "Only {n} days left! Renew soon to keep training." (0 = "Your membership ends today") | Allow |
| < 0 | `EXPIRED` | **Red** "Your subscription ended on {date}. Please renew at the front desk." No entry is stamped. | Deny |
| — | `FROZEN` / `INACTIVE` (set by staff) | "Membership on hold — please see the front desk." | Deny |
| — | Unknown ID | "Member ID not found. Please check and try again." | Deny |

Reminder thresholds (15 and 7) are stored in Settings so the owner can change them.
The rule lives in ONE backend service (`membership_status(member, today)`), used by the kiosk,
the door integration and the admin lists, and is fully unit-tested at each boundary
(16, 15, 8, 7, 1, 0, -1 days).

---

## MODULES

### Module 1: Authentication (staff only)

**Models:** User (role: `admin` | `staff`), RefreshToken

**Endpoints:** POST /auth/login, /auth/refresh · GET /auth/me · admin: CRUD /api/users

**Pages:** /login, /profile, /admin/staff

No public registration. The first admin is created by a seed/CLI command.

---

### Module 2: Members & Memberships

**Models:**
```
Member:
  - id, member_code (unique, the ID typed at the kiosk, e.g. "LEO0123")
  - full_name, phone, email (optional), gender, date_of_birth (optional)
  - photo_url (optional, shown in welcome popup)
  - status: active | frozen | inactive   (staff override)
  - biometric_user_id (optional, ID on the door device)
  - notes, created_at, updated_at

Plan:
  - id, name (e.g. "1 Month", "3 Months", "60-Day Weight Loss Challenge")
  - duration_days, price (INR, informational until payments), is_active

Membership:            # one row per purchase/renewal: keeps history
  - id, member_id (FK), plan_id (FK)
  - start_date, end_date
  - amount_paid (optional), payment_note (optional, cash/UPI ref)
  - created_by (FK User), created_at
```
A member's current end date = the latest `Membership.end_date`. Renewing creates a new
Membership that starts the day after the current end date (or today, if already expired).

**Endpoints:**
```
GET    /api/members?search=&status=     - List (filter: active / due_soon / due_urgent / expired)
POST   /api/members                     - Create (auto-generates member_code)
GET    /api/members/{id}                - Detail + membership history + recent visits
PUT    /api/members/{id}                - Update
DELETE /api/members/{id}                - Soft delete (status=inactive)
POST   /api/members/{id}/renew          - Add a Membership for a plan
GET    /api/plans · POST/PUT /api/plans - Plan management (admin)
```

**Pages:**
```
/members              - Searchable table with coloured status chips (same colours as kiosk)
/members/new          - Create
/members/{id}         - Detail: status, end date, history, visits, Renew button
/members/{id}/edit    - Edit
/plans                - Plans (admin)
```

---

### Module 3: Kiosk Check-in / Check-out

**Model:**
```
Visit:
  - id, member_id (FK)
  - check_in_at (timestamptz), check_out_at (timestamptz, nullable)
  - check_in_source: kiosk | biometric | staff
  - check_out_source: kiosk | biometric | staff | auto
  - status_at_entry (ACTIVE / DUE_SOON / DUE_URGENT), days_left_at_entry
AccessAttempt:          # log of every scan, including denied ones
  - id, member_code_entered, member_id (nullable), result (allowed/denied/check_out),
    reason, source, created_at
```

**Toggle logic for `POST /api/kiosk/scan { member_code }`:**
1. Unknown ID → deny, log it.
2. Member has an **open Visit today** → stamp `check_out_at`, show "Goodbye {name}, see you
   next time!" plus the visit duration. (Allowed even if the membership has since expired.)
   - If the open visit started < 2 minutes ago, treat it as a double-entry: show
     "You're already checked in" and don't check out.
3. No open visit → evaluate status. If EXPIRED/FROZEN → deny with the red message.
   Otherwise create a Visit and return the welcome payload (name, photo, status, days_left,
   end_date, message, colour).
4. Open visits from earlier days are auto-closed at closing time (nightly job: 21:00 IST →
   `check_out_source=auto`) so members who forget to check out don't stay "in" forever.

**Kiosk auth:** an admin creates a Kiosk device in Settings and gets a long-lived device token;
the kiosk page stores it. Kiosk endpoints accept only this token (no staff login on the
public screen). Rate limited.

**Pages:**
```
/kiosk   - Full-screen, touch-friendly: big Leo logo, large numeric/alphanumeric keypad,
           ID field, Enter. On submit → animated popup (Framer Motion) for ~4 s showing the
           result colour, then it resets automatically. Live clock. Works in landscape on
           a tablet. Optional sound cue. Session never expires.
```

---

### Module 4: Biometric Door Access (Fingerprint + Face)

**Goal:** the door opens only if the membership is live. Same rule as the kiosk.

**Design (device-agnostic, adapter pattern):**
- `AccessDevice` model: id, name, vendor, model, ip/serial, direction (in/out/both), last_seen_at.
- **Source of truth = this app.** Two complementary mechanisms:
  1. **Sync:** each member is enrolled on the device under `biometric_user_id`. A sync job
     (on renew/expire/freeze, plus every night) **enables** live members and **disables or
     sets an expiry date** on expired/frozen ones on the device. Then the door denies expired
     members by itself, even if the server is offline.
  2. **Event push:** the device pushes each punch (fingerprint/face) to
     `POST /api/devices/{id}/events`. The app maps it to the member and records a Visit
     check-in or check-out with `source=biometric`, using the same toggle logic. A door used
     for entry and exit records in/out by punch order (or by device direction).
- Vendor adapter interface: `enable_user`, `disable_user`, `set_validity`, `parse_event`.
  The first adapter targets the client's actual device (see Open Questions; ZKTeco/eSSL
  push "ADMS" protocol is the common case in India).
- Admin page `/devices`: list devices, last seen, Sync now, recent events.

**Build order:** the kiosk flow first (Phase 1). Door adapter in Phase 2, once the device
make/model is confirmed. Until then, build the adapter interface plus a mock adapter with tests.

---

### Module 5: Dashboard & Reports

**Pages:**
- `/dashboard` — Inside now (open visits, with a staff "check out" action), today's check-ins,
  members due in ≤ 15 days (light orange) and ≤ 7 days (bright orange) with a click-to-call
  phone number, recently expired, denied attempts today.
- `/attendance` — Visits by date range or member; CSV export.
- `/settings` — Gym name, logo, hours, reminder thresholds (15/7), auto-checkout time,
  kiosk devices/tokens.

---

## BRANDING

- Logo from the website (download it into the frontend assets; do not hot-link).
- Bold, uppercase headings; energetic gym look; dark background on the kiosk.
- **Brand colours: not yet confirmed.** Pull them from the logo, or ask the client.
- Status colours (fixed, WCAG AA text contrast):
  ACTIVE green `#16A34A` · DUE_SOON light orange `#FDBA74` (dark text) ·
  DUE_URGENT bright orange `#F97316` · EXPIRED red `#DC2626`

---

## MVP SCOPE

Phase 1 (Must Have):
- [x] Staff/admin login (JWT)
- [ ] Members, plans, renewals with membership history
- [ ] Kiosk check-in/check-out by member ID, with time stamps
- [ ] Welcome popup with 15-day (light orange) / 7-day (bright orange) / expired (red) logic
- [ ] Expired members denied at the kiosk
- [ ] Dashboard: inside now, due soon, expired
- [ ] Auto check-out of forgotten visits
- [ ] Attendance report + CSV export

Phase 2:
- [ ] Biometric door adapter (fingerprint + face) for the client's device: sync + event push
- [ ] WhatsApp/SMS renewal reminders at 15 and 7 days

Phase 3:
- [ ] Online payments / renewals (Razorpay)
- [ ] Google review prompt (link to the Google profile) after X visits

---

## ACCEPTANCE CRITERIA

- [ ] Entering a valid live ID stamps check-in (IST shown) and shows the welcome popup
- [ ] Entering the same ID again stamps check-out; a double tap within 2 min does not
- [ ] days_left 8–15 → light orange reminder; 0–7 → bright orange; < 0 → "subscription ended" and no entry
- [ ] Frozen/inactive/unknown IDs are denied and logged
- [ ] Renewing an expired member immediately allows entry
- [ ] Status boundary tests pass (16/15/8/7/1/0/-1 days)
- [ ] Kiosk endpoints reject requests without a valid kiosk token
- [ ] Door adapter interface + mock adapter tested; expired member → disabled on device
- [ ] 80%+ test coverage
- [ ] Docker builds successfully

---

## OPEN QUESTIONS (for the client)

1. Fingerprint/face device **brand and model** (e.g. ZKTeco, eSSL, Hikvision, Matrix)? Does
   it support cloud/ADMS push, or only LAN SDK? One door for in and out, or separate readers?
2. Member ID format. Keep existing IDs (are members already numbered?) or auto-generate "LEO0001"?
3. Brand colours / fonts (not available from the website text).
4. Plan list and prices (the website only says "Training Program Starts From 3500").
5. Hosting: local PC at the gym, or a cloud server? (The door devices need to reach it.)

---

## RUN

```bash
/generate-prp INITIAL.md
/execute-prp PRPs/leo-fitness-checkin-prp.md
```
