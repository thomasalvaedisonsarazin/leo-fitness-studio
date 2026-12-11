"""Request dependencies: DB session, staff auth, kiosk auth, rate limiting."""

import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token, sha256
from app.clock import now_utc
from app.database import get_db
from app.models import KioskDevice, User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    if creds is None:
        raise unauthorized
    data = decode_access_token(creds.credentials)
    if data is None:
        raise unauthorized
    user = db.get(User, int(data["sub"]))
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only")
    return user


def get_kiosk_device(
    x_kiosk_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> KioskDevice:
    if not x_kiosk_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Kiosk not set up")
    device = db.scalar(
        select(KioskDevice).where(
            KioskDevice.token_hash == sha256(x_kiosk_token), KioskDevice.is_active.is_(True)
        )
    )
    if device is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Kiosk token invalid or revoked")
    device.last_seen_at = now_utc()
    db.commit()
    return device


def forbid_in_demo() -> None:
    """The public demo shares one owner login: block changes that would lock others out."""
    from app.config import settings

    if settings.DEMO_MODE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This is turned off in the demo version.")


class RateLimiter:
    """Sliding-window limiter, in memory. Fine for this single-process app."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window = window_seconds
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                raise HTTPException(
                    status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Please wait a minute."
                )
            q.append(now)

    def reset(self) -> None:
        with self.lock:
            self.hits.clear()


login_limiter = RateLimiter(limit=5, window_seconds=60)
kiosk_limiter = RateLimiter(limit=30, window_seconds=60)


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"
