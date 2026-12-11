from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import (
    create_access_token,
    hash_secret,
    new_token,
    refresh_expiry,
    sha256,
    verify_secret,
)
from app.clock import now_utc
from app.database import get_db
from app.dependencies import client_key, forbid_in_demo, get_current_user, login_limiter
from app.models import RefreshToken, User
from app.schemas import (
    ChangePasswordIn,
    LoginIn,
    PinLoginIn,
    RefreshIn,
    TokenOut,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(u: User) -> UserOut:
    out = UserOut.model_validate(u)
    out.has_pin = bool(u.pin_hash)
    return out


def issue_tokens(db: Session, user: User) -> TokenOut:
    raw = new_token()
    db.add(RefreshToken(user_id=user.id, token_hash=sha256(raw), expires_at=refresh_expiry()))
    user.last_login_at = now_utc()
    db.commit()
    return TokenOut(access_token=create_access_token(user.id, user.role), refresh_token=raw)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    login_limiter.check(f"login:{client_key(request)}")
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not user.is_active or not verify_secret(body.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return issue_tokens(db, user)


@router.post("/pin-login", response_model=TokenOut)
def pin_login(body: PinLoginIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    """Unlock the staff panel from the kiosk screen with a staff PIN."""
    login_limiter.check(f"pin:{client_key(request)}")
    for user in db.scalars(
        select(User).where(User.is_active.is_(True), User.pin_hash.is_not(None))
    ):
        if verify_secret(body.pin, user.pin_hash):
            return issue_tokens(db, user)
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong PIN")


@router.post("/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, db: Session = Depends(get_db)) -> TokenOut:
    rt = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == sha256(body.refresh_token))
    )
    if rt is None or rt.revoked_at is not None or rt.expires_at < now_utc():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired, please log in again")
    user = db.get(User, rt.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account disabled")
    rt.revoked_at = now_utc()  # rotate: each refresh token works once
    return issue_tokens(db, user)


@router.post("/logout", status_code=204)
def logout(body: RefreshIn, db: Session = Depends(get_db)) -> None:
    rt = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == sha256(body.refresh_token))
    )
    if rt is not None and rt.revoked_at is None:
        rt.revoked_at = now_utc()
        db.commit()


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return user_out(user)


@router.post("/change-password", response_model=UserOut, dependencies=[Depends(forbid_in_demo)])
def change_password(
    body: ChangePasswordIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    if not verify_secret(body.current_password, user.hashed_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong")
    user.hashed_password = hash_secret(body.new_password)
    if body.new_pin:
        ensure_pin_unique(db, body.new_pin, exclude_user_id=user.id)
        user.pin_hash = hash_secret(body.new_pin)
    db.commit()
    return user_out(user)


def ensure_pin_unique(db: Session, pin: str, exclude_user_id: int | None = None) -> None:
    """PIN login has no username, so each staff PIN must be different."""
    for other in db.scalars(select(User).where(User.pin_hash.is_not(None))):
        if other.id != exclude_user_id and verify_secret(pin, other.pin_hash):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "That PIN is already used by someone else"
            )
