"""Password/PIN hashing (bcrypt) and JWT handling (PyJWT)."""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.clock import now_utc
from app.config import settings


def hash_secret(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(settings.BCRYPT_ROUNDS)).decode()


def verify_secret(plain: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except ValueError:
        return False


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def create_access_token(user_id: int, role: str) -> str:
    now = now_utc()
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        # Expiry is checked against the app clock (app.clock), not the library's,
        # so every time rule in the app follows one clock.
        data: dict[str, Any] = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"verify_exp": False, "verify_iat": False, "require": ["exp", "sub"]},
        )
    except jwt.PyJWTError:
        return None
    if data.get("type") != "access" or data["exp"] <= now_utc().timestamp():
        return None
    return data


def refresh_expiry() -> datetime:
    return now_utc() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
