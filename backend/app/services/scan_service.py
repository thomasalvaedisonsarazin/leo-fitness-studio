"""Check-in / check-out toggle. Shared by the kiosk and (Phase 2) the biometric door.

Order of checks for one scan:
  1. Unknown code                       -> denied (NOT_FOUND)
  2. Close stale open visits (from a previous day, past auto-checkout time)
  3. Open visit exists:
       opened < duplicate window ago    -> duplicate ("already checked in")
       otherwise                        -> check_out
  4. Just checked out < window ago      -> duplicate ("just checked out")
  5. Membership not live                -> denied (no Visit created)
  6. Otherwise                          -> check_in
"""

import base64
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import local_date_of, local_to_utc, now_utc
from app.config import settings
from app.models import AccessAttempt, Member, Visit
from app.services.membership_service import normalise_code, status_of
from app.services.messages import (
    check_in_message,
    check_out_message,
    denied_message,
    first_name,
)
from app.services.settings_service import get_gym_settings, parse_hhmm


@dataclass
class ScanResult:
    result: str  # check_in | check_out | denied | duplicate
    reason: str
    title: str
    message: str
    colour: str
    time: datetime
    member: Member | None = None
    status: str | None = None
    days_left: int | None = None
    end_date: str | None = None


def is_stale(visit: Visit, now: datetime, cutoff_hhmm: str) -> bool:
    """An open visit is stale once its day's auto-checkout time has passed.

    A visit that *started* after that time (a late check-in) is only stale from
    the next day, so it isn't closed the moment it opens.
    """
    day = local_date_of(visit.check_in_at)
    cutoff = local_to_utc(day, parse_hhmm(cutoff_hhmm))
    if visit.check_in_at >= cutoff:
        return local_date_of(now) > day
    return now >= cutoff


def close_stale_visits(db: Session, member_id: int | None = None) -> int:
    """Auto-close stale open visits, stamping that day's auto-checkout time.

    Runs from the nightly job, on startup (the laptop may have been off at 21:00),
    and before every scan.
    """
    now = now_utc()
    hhmm = get_gym_settings(db).auto_checkout_time
    q = select(Visit).where(Visit.check_out_at.is_(None))
    if member_id is not None:
        q = q.where(Visit.member_id == member_id)
    closed = 0
    for v in db.scalars(q):
        if is_stale(v, now, hhmm):
            cutoff = local_to_utc(local_date_of(v.check_in_at), parse_hhmm(hhmm))
            v.check_out_at = max(cutoff, v.check_in_at)
            v.check_out_source = "auto"
            closed += 1
    if closed:
        db.flush()  # sessions don't autoflush: later queries must see these closures
    return closed


def photo_data_url(member: Member) -> str | None:
    if not member.photo_path:
        return None
    p = settings.photos_dir / Path(member.photo_path).name
    if not p.is_file():
        return None
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()


def _log(
    db: Session,
    code: str,
    member: Member | None,
    result: str,
    reason: str,
    source: str,
    device_id: int | None,
) -> None:
    db.add(
        AccessAttempt(
            member_code_entered=code[:40],
            member_id=member.id if member else None,
            result=result,
            reason=reason,
            source=source,
            device_id=device_id,
            created_at=now_utc(),
        )
    )


def scan(
    db: Session, raw_code: str, source: str = "kiosk", device_id: int | None = None
) -> ScanResult:
    now = now_utc()
    code = normalise_code(raw_code)
    gs = get_gym_settings(db)
    window = timedelta(seconds=gs.duplicate_window_seconds)

    member = db.scalar(select(Member).where(Member.member_code == code)) if code else None
    if member is None and code.isdigit():
        # Members may type just their number on the keypad: "12" -> "LEO0012".
        code = f"{gs.member_code_prefix}{int(code):04d}"
        member = db.scalar(select(Member).where(Member.member_code == code))
    if member is None:
        title, msg = denied_message(None, None)
        _log(db, code or raw_code, None, "denied", "NOT_FOUND", source, device_id)
        db.commit()
        return ScanResult("denied", "NOT_FOUND", title, msg, "denied", now)

    close_stale_visits(db, member.id)
    res = status_of(db, member)
    name = first_name(member.full_name)

    def done(result: str, reason: str, title: str, message: str, colour: str) -> ScanResult:
        assert member is not None
        _log(db, code, member, result, reason, source, device_id)
        db.commit()
        return ScanResult(
            result, reason, title, message, colour, now,
            member=member,
            status=res.status.value,
            days_left=res.days_left,
            end_date=res.end_date.isoformat() if res.end_date else None,
        )  # fmt: skip

    open_visit = db.scalar(
        select(Visit).where(Visit.member_id == member.id, Visit.check_out_at.is_(None))
    )
    if open_visit is not None:
        if now - open_visit.check_in_at < window:
            return done(
                "duplicate", "ALREADY_IN", f"You're already checked in, {name}",
                "Have a great workout! Enter your ID again when you leave.", res.colour,
            )  # fmt: skip
        open_visit.check_out_at = now
        open_visit.check_out_source = source
        minutes = int((now - open_visit.check_in_at).total_seconds() // 60)
        title, msg = check_out_message(member.full_name, minutes)
        return done("check_out", res.status.value, title, msg, "checkout")

    last = db.scalar(
        select(Visit)
        .where(Visit.member_id == member.id, Visit.check_out_at.is_not(None))
        .order_by(Visit.check_out_at.desc())
        .limit(1)
    )
    if (
        last is not None
        and last.check_out_at is not None
        and last.check_out_source != "auto"
        and now - last.check_out_at < window
    ):
        return done(
            "duplicate", "JUST_OUT", f"You've just checked out, {name}",
            "See you next time!", "checkout",
        )  # fmt: skip

    if not res.allowed:
        title, msg = denied_message(member.full_name, res)
        return done("denied", res.status.value, title, msg, "denied")

    db.add(
        Visit(
            member_id=member.id,
            check_in_at=now,
            check_in_source=source,
            status_at_entry=res.status.value,
            days_left_at_entry=res.days_left,
        )
    )
    title, msg = check_in_message(member.full_name, res)
    return done("check_in", res.status.value, title, msg, res.colour)
