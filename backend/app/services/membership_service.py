"""Members, renewals and the cached current_end_date."""

import re
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import local_today
from app.exceptions import BadRequestError
from app.models import Member, Membership, Plan
from app.services.membership_status import StatusResult, membership_status
from app.services.settings_service import get_gym_settings


def normalise_code(code: str) -> str:
    return re.sub(r"\s+", "", code).upper()


def next_member_code(db: Session, prefix: str) -> str:
    codes = db.scalars(select(Member.member_code).where(Member.member_code.like(f"{prefix}%")))
    highest = 0
    for c in codes:
        tail = c[len(prefix) :]
        if tail.isdigit():
            highest = max(highest, int(tail))
    return f"{prefix}{highest + 1:04d}"


def refresh_current_end(db: Session, member: Member) -> None:
    member.current_end_date = db.scalar(
        select(func.max(Membership.end_date)).where(Membership.member_id == member.id)
    )


def renewal_dates(current_end: date | None, today: date, duration_days: int) -> tuple[date, date]:
    """Renewal starts the day after the current end, or today if already expired."""
    start = today if current_end is None or current_end < today else current_end + timedelta(1)
    return start, start + timedelta(days=duration_days - 1)


def renew(
    db: Session,
    member: Member,
    plan: Plan,
    created_by: int | None,
    start_date: date | None = None,
    end_date: date | None = None,
    amount_paid_inr: int | None = None,
    payment_note: str | None = None,
) -> Membership:
    if not plan.is_active:
        raise BadRequestError("This plan is no longer offered")
    auto_start, auto_end = renewal_dates(member.current_end_date, local_today(), plan.duration_days)
    start = start_date or auto_start
    end = end_date or (start + timedelta(days=plan.duration_days - 1) if start_date else auto_end)
    if end < start:
        raise BadRequestError("End date must be on or after start date")
    ms = Membership(
        member_id=member.id,
        plan_id=plan.id,
        start_date=start,
        end_date=end,
        amount_paid_inr=amount_paid_inr,
        payment_note=payment_note,
        created_by=created_by,
    )
    db.add(ms)
    db.flush()
    refresh_current_end(db, member)
    return ms


def status_of(db: Session, member: Member, today: date | None = None) -> StatusResult:
    gs = get_gym_settings(db)
    return membership_status(
        member.status,
        member.current_end_date,
        today or local_today(),
        soon_days=gs.soon_days,
        urgent_days=gs.urgent_days,
    )
