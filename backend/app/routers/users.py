from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import hash_secret
from app.database import get_db
from app.dependencies import forbid_in_demo, require_admin
from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import User
from app.routers.auth import ensure_pin_unique, user_out
from app.schemas import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/api/users", tags=["users"], dependencies=[Depends(require_admin)])
WRITE = [Depends(forbid_in_demo)]


@router.get("", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)) -> list[UserOut]:
    return [user_out(u) for u in db.scalars(select(User).order_by(User.full_name))]


@router.post("", response_model=UserOut, status_code=201, dependencies=WRITE)
def create_user(body: UserCreate, db: Session = Depends(get_db)) -> UserOut:
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise ConflictError("A user with this email already exists")
    if body.pin:
        ensure_pin_unique(db, body.pin)
    u = User(
        email=email,
        full_name=body.full_name,
        role=body.role,
        hashed_password=hash_secret(body.password),
        pin_hash=hash_secret(body.pin) if body.pin else None,
    )
    db.add(u)
    db.commit()
    return user_out(u)


@router.put("/{user_id}", response_model=UserOut, dependencies=WRITE)
def update_user(
    user_id: int,
    body: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserOut:
    u = db.get(User, user_id)
    if u is None:
        raise NotFoundError("User")
    if u.id == admin.id and (body.is_active is False or body.role == "staff"):
        raise BadRequestError("You can't disable or demote your own account")
    if body.full_name is not None:
        u.full_name = body.full_name
    if body.role is not None:
        u.role = body.role
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.password:
        u.hashed_password = hash_secret(body.password)
    if body.pin:
        ensure_pin_unique(db, body.pin, exclude_user_id=u.id)
        u.pin_hash = hash_secret(body.pin)
    db.commit()
    return user_out(u)
