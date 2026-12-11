import os
import tempfile
from collections.abc import Iterator
from datetime import UTC, datetime, time, timedelta

_TMP = tempfile.mkdtemp(prefix="leo-test-")
os.environ["DATA_DIR"] = _TMP
os.environ["BACKUP_DIR"] = os.path.join(_TMP, "backups")
os.environ["ENABLE_SCHEDULER"] = "false"
os.environ["DEMO_MODE"] = "false"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["FRONTEND_DIST"] = os.path.join(_TMP, "no-dist")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.auth.security import hash_secret  # noqa: E402
from app.clock import FixedClock, local_to_utc, set_clock  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.dependencies import kiosk_limiter, login_limiter  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.services.seed import seed_defaults  # noqa: E402

# 11 Dec 2026, 07:00 IST: a morning session at the gym.
START = local_to_utc(datetime(2026, 12, 11).date(), time(7, 0))


@pytest.fixture
def clock() -> Iterator[FixedClock]:
    c = FixedClock(START)
    set_clock(c)
    yield c
    set_clock(FixedClock(datetime.now(UTC)))


@pytest.fixture(autouse=True)
def fresh_db(clock: FixedClock) -> Iterator[None]:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    login_limiter.reset()
    kiosk_limiter.reset()
    with SessionLocal() as db:
        seed_defaults(db)
        db.add_all(
            [
                User(
                    email="owner@leo.in",
                    full_name="Owner",
                    role="admin",
                    hashed_password=hash_secret("ownerpass1"),
                    pin_hash=hash_secret("1234"),
                ),
                User(
                    email="desk@leo.in",
                    full_name="Desk",
                    role="staff",
                    hashed_password=hash_secret("deskpass1"),
                    pin_hash=hash_secret("5678"),
                ),
            ]
        )
        db.commit()
    yield


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as s:
        yield s


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def admin(client: TestClient) -> dict[str, str]:
    return _login(client, "owner@leo.in", "ownerpass1")


@pytest.fixture
def staff(client: TestClient) -> dict[str, str]:
    return _login(client, "desk@leo.in", "deskpass1")


@pytest.fixture
def kiosk(client: TestClient, staff: dict[str, str]) -> dict[str, str]:
    r = client.post("/api/kiosk-devices", json={"name": "Front Desk"}, headers=staff)
    assert r.status_code == 201
    return {"X-Kiosk-Token": r.json()["token"]}


def plan_id(client: TestClient, headers: dict[str, str], name: str = "1 Month") -> int:
    plans = client.get("/api/plans", headers=headers).json()
    return next(p["id"] for p in plans if p["name"] == name)


def make_member(
    client: TestClient,
    headers: dict[str, str],
    name: str = "Ravi Kumar",
    days_left: int | None = 40,
    **extra: object,
) -> dict[str, object]:
    """Create a member whose plan ends `days_left` days from the fixed 'today'."""
    body: dict[str, object] = {"full_name": name, "phone": "9876543210", **extra}
    if days_left is not None:
        today = datetime(2026, 12, 11).date()
        end = today + timedelta(days=days_left)
        body["plan_id"] = plan_id(client, headers)
        body["start_date"] = (end - timedelta(days=29)).isoformat()
    r = client.post("/api/members", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]
