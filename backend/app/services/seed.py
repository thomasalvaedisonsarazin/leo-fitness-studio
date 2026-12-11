"""Default data (plans, settings) and the sample data used by the online demo."""

import logging
import random
from datetime import time, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.security import hash_secret, sha256
from app.clock import local_to_utc, local_today, now_utc
from app.database import Base, engine
from app.models import (
    AccessAttempt,
    KioskDevice,
    Member,
    Membership,
    Plan,
    RefreshToken,
    User,
    Visit,
)
from app.services.membership_service import refresh_current_end
from app.services.settings_service import get_gym_settings

log = logging.getLogger(__name__)

DEFAULT_PLANS = [
    ("1 Month", 30),
    ("3 Months", 90),
    ("6 Months", 180),
    ("12 Months", 365),
    ("60-Day Transformation Challenge", 60),
]

DEMO_ADMIN = ("owner@leofitness.demo", "LeoDemo@2026", "Gym Owner (Demo)", "1234")
DEMO_STAFF = ("desk@leofitness.demo", "LeoDesk@2026", "Front Desk (Demo)", "5678")

# (name, days_left_or_None, member_status) - first six are the "try these" kiosk IDs.
DEMO_MEMBERS: list[tuple[str, int | None, str]] = [
    ("Arun Kumar", 120, "active"),
    ("Priya Ramesh", 12, "active"),
    ("Karthik Selvam", 5, "active"),
    ("Divya Murugan", 0, "active"),
    ("Suresh Babu", -9, "active"),
    ("Lakshmi Narayanan", 60, "frozen"),
    ("Vignesh Raj", 45, "active"),
    ("Meena Krishnan", 88, "active"),
    ("Rahul Prakash", 14, "active"),
    ("Sangeetha Devi", 9, "active"),
    ("Mohammed Irfan", 3, "active"),
    ("Deepa Shankar", 1, "active"),
    ("Ganesh Moorthy", 200, "active"),
    ("Anitha Rajan", 30, "active"),
    ("Kumaran Velu", -2, "active"),
    ("Revathi Sundar", -25, "active"),
    ("Balaji Srinivasan", 75, "active"),
    ("Nandhini Saravanan", 7, "active"),
    ("Ramesh Babu", 150, "active"),
    ("Kavitha Anand", 22, "active"),
    ("Dinesh Kannan", 340, "active"),
    ("Pooja Venkat", None, "active"),
]


def seed_defaults(db: Session) -> None:
    get_gym_settings(db)
    if db.scalar(select(Plan).limit(1)) is None:
        for name, days in DEFAULT_PLANS:
            db.add(Plan(name=name, duration_days=days))
    db.commit()


def _plan_for(days_total: int, plans: list[Plan]) -> Plan:
    return min(plans, key=lambda p: abs(p.duration_days - days_total))


def seed_demo(db: Session, rng_seed: int = 7) -> None:
    """Fill an empty database with realistic sample data, relative to today."""
    rng = random.Random(rng_seed)
    seed_defaults(db)
    plans = list(db.scalars(select(Plan)))
    prices = {30: 3500, 90: 9500, 180: 17000, 365: 30000, 60: 6500}
    for p in plans:
        p.price_inr = prices.get(p.duration_days, p.price_inr)

    for email, pw, name, pin in (DEMO_ADMIN, DEMO_STAFF):
        db.add(
            User(
                email=email,
                hashed_password=hash_secret(pw),
                full_name=name,
                role="admin" if email == DEMO_ADMIN[0] else "staff",
                pin_hash=hash_secret(pin),
            )
        )
    db.flush()

    today = local_today()
    phones = iter(rng.sample(range(70000_00000, 99999_99999), len(DEMO_MEMBERS)))
    members: list[Member] = []
    for i, (name, days_left, status) in enumerate(DEMO_MEMBERS, start=1):
        m = Member(
            member_code=f"LEO{i:04d}",
            full_name=name,
            phone=str(next(phones)),
            status=status,
            gender="female" if name.split()[0] in _FEMALE else "male",
        )
        db.add(m)
        db.flush()
        if days_left is not None:
            plan = _plan_for(max(days_left, 30), plans)
            end = today + timedelta(days=days_left)
            start = end - timedelta(days=plan.duration_days - 1)
            db.add(
                Membership(
                    member_id=m.id,
                    plan_id=plan.id,
                    start_date=start,
                    end_date=end,
                    amount_paid_inr=plan.price_inr,
                    payment_note="Cash",
                )
            )
            db.flush()
        refresh_current_end(db, m)
        members.append(m)

    # Two weeks of attendance for members who were live on each day.
    for back in range(14, 0, -1):
        day = today - timedelta(days=back)
        for m in members:
            if m.status != "active" or m.current_end_date is None or m.current_end_date < day:
                continue
            if rng.random() < 0.55:
                morning = rng.random() < 0.6
                hh = rng.randint(6, 10) if morning else rng.randint(17, 19)
                cin = local_to_utc(day, time(hh, rng.choice([0, 10, 20, 30, 40, 50])))
                days_left = (m.current_end_date - day).days
                db.add(
                    Visit(
                        member_id=m.id,
                        check_in_at=cin,
                        check_out_at=cin + timedelta(minutes=rng.randint(45, 105)),
                        check_in_source="kiosk",
                        check_out_source="kiosk",
                        status_at_entry=_status_name(days_left),
                        days_left_at_entry=days_left,
                    )
                )

    # A few people "inside now".
    now = now_utc()
    for m, mins in ((members[6], 35), (members[7], 20), (members[12], 8)):
        db.add(
            Visit(
                member_id=m.id,
                check_in_at=now - timedelta(minutes=mins),
                check_in_source="kiosk",
                status_at_entry="ACTIVE",
                days_left_at_entry=(m.current_end_date - today).days,  # type: ignore[operator]
            )
        )

    gs = get_gym_settings(db)
    gs.clock_confirmed_at = now
    db.commit()
    log.info("Demo data seeded for %s", today)


def _status_name(days_left: int) -> str:
    if days_left <= 7:
        return "DUE_URGENT"
    if days_left <= 15:
        return "DUE_SOON"
    return "ACTIVE"


_FEMALE = {
    "Priya",
    "Divya",
    "Lakshmi",
    "Meena",
    "Sangeetha",
    "Deepa",
    "Anitha",
    "Revathi",
    "Nandhini",
    "Kavitha",
    "Pooja",
}


def reset_demo(db: Session) -> None:
    """Wipe everything except kiosk devices (so demo kiosks keep working) and reseed."""
    for model in (AccessAttempt, Visit, Membership, Member, RefreshToken, User, Plan):
        db.execute(delete(model))
    db.commit()
    seed_demo(db)


def ensure_demo_kiosk(db: Session) -> str:
    """Demo only: a public kiosk token, so visitors can try the kiosk without staff login."""
    token = "demo-kiosk-token"
    if db.scalar(select(KioskDevice).where(KioskDevice.token_hash == sha256(token))) is None:
        db.add(KioskDevice(name="Demo Kiosk", token_hash=sha256(token)))
        db.commit()
    return token


def create_all() -> None:
    """Used by tests and the demo container; real installs use Alembic migrations."""
    Base.metadata.create_all(engine)
