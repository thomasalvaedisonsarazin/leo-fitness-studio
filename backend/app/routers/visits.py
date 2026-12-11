import csv
import io
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.clock import LOCAL_TZ, local_to_utc, local_today, now_utc, to_local
from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.exceptions import BadRequestError, NotFoundError
from app.models import AccessAttempt, Member, Visit
from app.routers.members import visit_out
from app.schemas import AttemptOut, DashboardOut, DueItem, Page, VisitOut
from app.services.scan_service import close_stale_visits
from app.services.settings_service import get_gym_settings

router = APIRouter(prefix="/api", tags=["visits"], dependencies=[Depends(get_current_user)])


def _day_bounds(d_from: date, d_to: date) -> tuple[datetime, datetime]:
    """UTC range covering local (IST) days d_from..d_to inclusive."""
    return local_to_utc(d_from, time(0, 0)), local_to_utc(d_to + timedelta(1), time(0, 0))


def _due(members: list[Member], today: date) -> list[DueItem]:
    return [
        DueItem(
            member_id=m.id,
            member_code=m.member_code,
            full_name=m.full_name,
            phone=m.phone,
            end_date=m.current_end_date,  # type: ignore[arg-type]
            days_left=(m.current_end_date - today).days,  # type: ignore[operator]
        )
        for m in members
    ]


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    if close_stale_visits(db):
        db.commit()
    gs = get_gym_settings(db)
    now = now_utc()
    today = local_today()
    start, end = _day_bounds(today, today)
    active = Member.status == "active"
    by_end = Member.current_end_date

    inside = db.scalars(
        select(Visit)
        .options(joinedload(Visit.member))
        .where(Visit.check_out_at.is_(None))
        .order_by(Visit.check_in_at)
    ).all()
    today_count = db.scalar(
        select(func.count()).where(Visit.check_in_at >= start, Visit.check_in_at < end)
    )
    urgent = db.scalars(
        select(Member)
        .where(active, by_end >= today, by_end <= today + timedelta(gs.urgent_days))
        .order_by(by_end)
    ).all()
    soon = db.scalars(
        select(Member)
        .where(
            active,
            by_end > today + timedelta(gs.urgent_days),
            by_end <= today + timedelta(gs.soon_days),
        )
        .order_by(by_end)
    ).all()
    expired = db.scalars(
        select(Member)
        .where(active, by_end < today, by_end >= today - timedelta(30))
        .order_by(by_end.desc())
    ).all()
    denied = db.scalars(
        select(AccessAttempt)
        .options(joinedload(AccessAttempt.member))
        .where(
            AccessAttempt.result == "denied",
            AccessAttempt.created_at >= start,
            AccessAttempt.created_at < end,
        )
        .order_by(AccessAttempt.created_at.desc())
        .limit(50)
    ).all()
    total = db.scalar(select(func.count()).select_from(Member).where(Member.status != "inactive"))
    live = db.scalar(select(func.count()).select_from(Member).where(active, by_end >= today))

    latest = db.scalar(select(func.max(Visit.check_in_at)))
    warning = None
    if latest is not None and latest > now + timedelta(minutes=5):
        warning = (
            "The laptop clock seems to have gone back in time: the last check-in "
            f"was at {to_local(latest):%d %b %Y %H:%M}. Please check the date and time."
        )
    usb_overdue = gs.last_usb_backup_at is None or now - gs.last_usb_backup_at > timedelta(days=7)

    return DashboardOut(
        now=now,
        timezone=str(LOCAL_TZ),
        inside_now=[visit_out(v) for v in inside],
        today_checkins=today_count or 0,
        due_urgent=_due(list(urgent), today),
        due_soon=_due(list(soon), today),
        expired_recent=_due(list(expired), today),
        denied_today=[
            AttemptOut(
                id=a.id,
                member_code_entered=a.member_code_entered,
                member_name=a.member.full_name if a.member else None,
                result=a.result,
                reason=a.reason,
                source=a.source,
                created_at=a.created_at,
            )
            for a in denied
        ],
        total_members=total or 0,
        live_members=live or 0,
        clock_confirmed_at=gs.clock_confirmed_at,
        clock_warning=warning,
        last_usb_backup_at=gs.last_usb_backup_at,
        usb_backup_overdue=usb_overdue and not settings.DEMO_MODE,
        demo_mode=settings.DEMO_MODE,
    )


@router.post("/visits/{visit_id}/checkout", response_model=VisitOut)
def staff_checkout(visit_id: int, db: Session = Depends(get_db)) -> VisitOut:
    v = db.get(Visit, visit_id)
    if v is None:
        raise NotFoundError("Visit")
    if v.check_out_at is not None:
        raise BadRequestError("This visit is already checked out")
    v.check_out_at = now_utc()
    v.check_out_source = "staff"
    db.commit()
    return visit_out(v)


def _visits_query(d_from: date, d_to: date, member_id: int | None) -> Select[Visit]:
    if d_to < d_from:
        raise BadRequestError("'To' date must be on or after 'From' date")
    start, end = _day_bounds(d_from, d_to)
    q = (
        select(Visit)
        .options(joinedload(Visit.member))
        .where(Visit.check_in_at >= start, Visit.check_in_at < end)
    )
    if member_id:
        q = q.where(Visit.member_id == member_id)
    return q


@router.get("/visits", response_model=Page[VisitOut])
def list_visits(
    date_from: date = Query(default_factory=local_today, alias="from"),
    date_to: date = Query(default_factory=local_today, alias="to"),
    member_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
) -> Page[VisitOut]:
    q = _visits_query(date_from, date_to, member_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(
        q.order_by(Visit.check_in_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Page[VisitOut](
        items=[visit_out(v) for v in rows], total=total, page=page, page_size=page_size
    )


def csv_safe(value: object) -> str:
    """Stop spreadsheet formula injection (a name like '=HYPERLINK(...)')."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


@router.get("/visits/export.csv")
def export_visits(
    date_from: date = Query(default_factory=local_today, alias="from"),
    date_to: date = Query(default_factory=local_today, alias="to"),
    member_id: int | None = None,
    db: Session = Depends(get_db),
) -> Response:
    q = _visits_query(date_from, date_to, member_id).order_by(Visit.check_in_at)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "Date",
            "Member ID",
            "Name",
            "Check in",
            "Check out",
            "Minutes",
            "Status at entry",
            "Check-out by",
        ]
    )
    for v in db.scalars(q):
        cin = to_local(v.check_in_at)
        cout = to_local(v.check_out_at) if v.check_out_at else None
        mins = int((v.check_out_at - v.check_in_at).total_seconds() // 60) if v.check_out_at else ""
        w.writerow(
            [
                cin.strftime("%d-%m-%Y"),
                csv_safe(v.member.member_code),
                csv_safe(v.member.full_name),
                cin.strftime("%H:%M"),
                cout.strftime("%H:%M") if cout else "",
                mins,
                v.status_at_entry,
                v.check_out_source or "",
            ]
        )
    name = f"attendance_{date_from.isoformat()}_to_{date_to.isoformat()}.csv"
    return Response(
        "ï»¿" + buf.getvalue(),  # BOM so Excel opens UTF-8 names correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/access-attempts", response_model=list[AttemptOut])
def list_attempts(
    day: date = Query(default_factory=local_today), db: Session = Depends(get_db)
) -> list[AttemptOut]:
    start, end = _day_bounds(day, day)
    rows = db.scalars(
        select(AccessAttempt)
        .options(joinedload(AccessAttempt.member))
        .where(AccessAttempt.created_at >= start, AccessAttempt.created_at < end)
        .order_by(AccessAttempt.created_at.desc())
        .limit(500)
    )
    return [
        AttemptOut(
            id=a.id,
            member_code_entered=a.member_code_entered,
            member_name=a.member.full_name if a.member else None,
            result=a.result,
            reason=a.reason,
            source=a.source,
            created_at=a.created_at,
        )
        for a in rows
    ]
