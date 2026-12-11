import io
from datetime import timedelta

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.adapters.door import sync_member
from app.clock import local_today
from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user, require_admin
from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import Member, Membership, Plan, User, Visit
from app.schemas import (
    MemberCreate,
    MemberDetailOut,
    MemberOut,
    MembershipOut,
    MembershipUpdate,
    MemberUpdate,
    Page,
    RenewIn,
    StatusOut,
    VisitOut,
)
from app.services.membership_service import (
    next_member_code,
    normalise_code,
    refresh_current_end,
    renew,
    status_of,
)
from app.services.settings_service import get_gym_settings

router = APIRouter(prefix="/api", tags=["members"], dependencies=[Depends(get_current_user)])

MAX_PHOTO_BYTES = 2 * 1024 * 1024


def member_out(db: Session, m: Member) -> MemberOut:
    out = MemberOut.model_validate(m)
    out.has_photo = bool(m.photo_path)
    r = status_of(db, m)
    out.membership = StatusOut(
        status=r.status.value,
        allowed=r.allowed,
        days_left=r.days_left,
        end_date=r.end_date,
        colour=r.colour,
    )
    return out


def visit_out(v: Visit) -> VisitOut:
    out = VisitOut.model_validate(v)
    out.member_name = v.member.full_name
    out.member_code = v.member.member_code
    return out


def status_filter(db: Session, status: str) -> ColumnElement[bool]:
    """Translate a computed status into an indexed date-range query."""
    gs = get_gym_settings(db)
    today = local_today()
    end = Member.current_end_date
    active = Member.status == "active"
    match status:
        case "ACTIVE":
            return and_(active, end > today + timedelta(gs.soon_days))
        case "DUE_SOON":
            return and_(
                active,
                end > today + timedelta(gs.urgent_days),
                end <= today + timedelta(gs.soon_days),
            )
        case "DUE_URGENT":
            return and_(active, end >= today, end <= today + timedelta(gs.urgent_days))
        case "EXPIRED":
            return and_(active, end < today)
        case "NO_PLAN":
            return and_(active, end.is_(None))
        case "FROZEN":
            return Member.status == "frozen"
        case "INACTIVE":
            return Member.status == "inactive"
        case "LIVE":
            return and_(active, end >= today)
    raise BadRequestError(f"Unknown status filter {status}")


@router.get("/members", response_model=Page[MemberOut])
def list_members(
    search: str = "",
    status: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Page[MemberOut]:
    q = select(Member)
    if not status:
        q = q.where(Member.status != "inactive")
    else:
        q = q.where(status_filter(db, status))
    if search.strip():
        s = f"%{search.strip()}%"
        q = q.where(
            or_(Member.full_name.ilike(s), Member.member_code.ilike(s), Member.phone.like(s))
        )
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(
        q.order_by(Member.full_name).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Page[MemberOut](
        items=[member_out(db, m) for m in rows], total=total, page=page, page_size=page_size
    )


def _get_member(db: Session, member_id: int) -> Member:
    m = db.get(Member, member_id)
    if m is None:
        raise NotFoundError("Member")
    return m


def _check_code_free(db: Session, code: str, exclude_id: int | None = None) -> None:
    existing = db.scalar(select(Member).where(Member.member_code == code))
    if existing is not None and existing.id != exclude_id:
        raise ConflictError(f"Member ID {code} is already used by {existing.full_name}")


@router.post("/members", response_model=MemberOut, status_code=201)
def create_member(
    body: MemberCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemberOut:
    gs = get_gym_settings(db)
    code = normalise_code(body.member_code) if body.member_code else ""
    code = code or next_member_code(db, gs.member_code_prefix)
    _check_code_free(db, code)
    m = Member(
        member_code=code,
        **body.model_dump(
            exclude={"member_code", "plan_id", "start_date", "amount_paid_inr", "payment_note"}
        ),
    )
    db.add(m)
    db.flush()
    if body.plan_id is not None:
        plan = db.get(Plan, body.plan_id)
        if plan is None:
            raise NotFoundError("Plan")
        renew(
            db,
            m,
            plan,
            user.id,
            start_date=body.start_date,
            amount_paid_inr=body.amount_paid_inr,
            payment_note=body.payment_note,
        )
    db.commit()
    sync_member(db, m)
    return member_out(db, m)


@router.get("/members/{member_id}", response_model=MemberDetailOut)
def get_member(member_id: int, db: Session = Depends(get_db)) -> MemberDetailOut:
    m = _get_member(db, member_id)
    base = member_out(db, m)
    memberships = []
    for ms in m.memberships:
        mo = MembershipOut.model_validate(ms)
        mo.plan_name = ms.plan.name
        memberships.append(mo)
    visits = db.scalars(
        select(Visit).where(Visit.member_id == m.id).order_by(Visit.check_in_at.desc()).limit(20)
    )
    return MemberDetailOut(
        **base.model_dump(), memberships=memberships, visits=[visit_out(v) for v in visits]
    )


@router.put("/members/{member_id}", response_model=MemberOut)
def update_member(member_id: int, body: MemberUpdate, db: Session = Depends(get_db)) -> MemberOut:
    m = _get_member(db, member_id)
    data = body.model_dump(exclude_unset=True)
    if data.get("member_code"):
        code = normalise_code(data["member_code"])
        _check_code_free(db, code, exclude_id=m.id)
        data["member_code"] = code
    else:
        data.pop("member_code", None)
    if data.get("status") is None:
        data.pop("status", None)
    for k, v in data.items():
        setattr(m, k, v)
    db.commit()
    sync_member(db, m)
    return member_out(db, m)


@router.delete("/members/{member_id}", status_code=204, dependencies=[Depends(require_admin)])
def deactivate_member(member_id: int, db: Session = Depends(get_db)) -> None:
    m = _get_member(db, member_id)
    m.status = "inactive"
    db.commit()
    sync_member(db, m)


@router.post("/members/{member_id}/renew", response_model=MemberOut)
def renew_member(
    member_id: int,
    body: RenewIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemberOut:
    m = _get_member(db, member_id)
    plan = db.get(Plan, body.plan_id)
    if plan is None:
        raise NotFoundError("Plan")
    renew(
        db,
        m,
        plan,
        user.id,
        start_date=body.start_date,
        end_date=body.end_date,
        amount_paid_inr=body.amount_paid_inr,
        payment_note=body.payment_note,
    )
    db.commit()
    sync_member(db, m)
    return member_out(db, m)


@router.put("/memberships/{ms_id}", response_model=MemberOut, dependencies=[Depends(require_admin)])
def update_membership(
    ms_id: int, body: MembershipUpdate, db: Session = Depends(get_db)
) -> MemberOut:
    ms = db.get(Membership, ms_id)
    if ms is None:
        raise NotFoundError("Membership")
    if body.end_date < body.start_date:
        raise BadRequestError("End date must be on or after start date")
    for k, v in body.model_dump().items():
        setattr(ms, k, v)
    db.flush()
    refresh_current_end(db, ms.member)
    db.commit()
    sync_member(db, ms.member)
    return member_out(db, ms.member)


@router.delete(
    "/memberships/{ms_id}", response_model=MemberOut, dependencies=[Depends(require_admin)]
)
def delete_membership(ms_id: int, db: Session = Depends(get_db)) -> MemberOut:
    ms = db.get(Membership, ms_id)
    if ms is None:
        raise NotFoundError("Membership")
    member = ms.member
    db.delete(ms)
    db.flush()
    refresh_current_end(db, member)
    db.commit()
    sync_member(db, member)
    return member_out(db, member)


@router.post("/members/{member_id}/photo", response_model=MemberOut)
async def upload_photo(
    member_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)
) -> MemberOut:
    m = _get_member(db, member_id)
    raw = await file.read(MAX_PHOTO_BYTES + 1)
    if len(raw) > MAX_PHOTO_BYTES:
        raise BadRequestError("Photo must be 2 MB or smaller")
    try:
        Image.open(io.BytesIO(raw)).verify()
        img: Image.Image = Image.open(io.BytesIO(raw)).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise BadRequestError("Please upload a JPG or PNG image") from exc
    img.thumbnail((400, 400))
    settings.photos_dir.mkdir(parents=True, exist_ok=True)
    name = f"member-{m.id}.jpg"  # server-chosen name: no path traversal possible
    img.save(settings.photos_dir / name, "JPEG", quality=85)
    m.photo_path = name
    db.commit()
    return member_out(db, m)


@router.get("/members/{member_id}/photo")
def get_photo(member_id: int, db: Session = Depends(get_db)) -> Response:
    m = _get_member(db, member_id)
    if not m.photo_path:
        raise NotFoundError("Photo")
    p = settings.photos_dir / f"member-{m.id}.jpg"
    if not p.is_file():
        raise NotFoundError("Photo")
    return Response(p.read_bytes(), media_type="image/jpeg")
