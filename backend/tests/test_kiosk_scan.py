from datetime import time, timedelta

import pytest
from fastapi.testclient import TestClient

from app.clock import FixedClock, local_to_utc
from tests.conftest import _login, make_member


def scan(client: TestClient, kiosk: dict[str, str], code: str) -> dict[str, object]:
    r = client.post("/api/kiosk/scan", json={"member_code": code}, headers=kiosk)
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


@pytest.mark.parametrize(
    ("days_left", "status", "colour", "phrase"),
    [
        (40, "ACTIVE", "active", "great workout"),
        (12, "DUE_SOON", "soon", "Gentle reminder"),
        (5, "DUE_URGENT", "urgent", "Only 5 days left"),
        (0, "DUE_URGENT", "urgent", "ends TODAY"),
    ],
)
def test_check_in_colours_and_messages(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str],
    days_left: int, status: str, colour: str, phrase: str,
) -> None:  # fmt: skip
    m = make_member(client, staff, days_left=days_left)
    r = scan(client, kiosk, str(m["member_code"]))
    assert r["result"] == "check_in"
    assert r["status"] == status
    assert r["colour"] == colour
    assert r["days_left"] == days_left
    assert phrase in str(r["message"])
    assert str(r["title"]).startswith("Welcome back, Ravi")


def test_expired_is_denied_and_no_visit(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str]
) -> None:
    m = make_member(client, staff, days_left=-1)
    r = scan(client, kiosk, str(m["member_code"]))
    assert r["result"] == "denied"
    assert r["status"] == "EXPIRED"
    assert "subscription has ended" in str(r["title"])
    visits = client.get("/api/visits", headers=staff).json()
    assert visits["total"] == 0


def test_unknown_code_denied_and_logged(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str]
) -> None:
    r = scan(client, kiosk, "nope123")
    assert r["result"] == "denied"
    assert r["reason"] == "NOT_FOUND"
    attempts = client.get("/api/access-attempts", headers=staff).json()
    assert attempts[0]["member_code_entered"] == "NOPE123"


def test_frozen_and_no_plan_denied(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str]
) -> None:
    frozen = make_member(client, staff, name="Frozen Person")
    client.put(f"/api/members/{frozen['id']}", json={**_basic(frozen), "status": "frozen"},
               headers=staff)  # fmt: skip
    assert scan(client, kiosk, str(frozen["member_code"]))["status"] == "FROZEN"
    no_plan = make_member(client, staff, name="New Person", days_left=None)
    r = scan(client, kiosk, str(no_plan["member_code"]))
    assert (r["result"], r["status"]) == ("denied", "NO_PLAN")


def _basic(m: dict[str, object]) -> dict[str, object]:
    return {"full_name": m["full_name"], "phone": m["phone"]}


def test_toggle_in_then_out_with_duplicate_guard(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str], clock: FixedClock
) -> None:
    code = str(make_member(client, staff)["member_code"])
    assert scan(client, kiosk, code)["result"] == "check_in"

    clock.at += timedelta(seconds=30)  # double tap on the way in
    assert scan(client, kiosk, code)["reason"] == "ALREADY_IN"

    clock.at += timedelta(minutes=75)
    out = scan(client, kiosk, code)
    assert out["result"] == "check_out"
    assert "1h 15m" in str(out["message"])

    clock.at += timedelta(seconds=20)  # double tap on the way out
    assert scan(client, kiosk, code)["reason"] == "JUST_OUT"

    clock.at += timedelta(hours=8)  # evening session, same day
    assert scan(client, kiosk, code)["result"] == "check_in"
    # the kiosk token never expires; the staff session did (30 min), so log in again
    assert client.get("/api/visits", headers=staff).status_code == 401
    fresh = _login(client, "desk@leo.in", "deskpass1")
    assert client.get("/api/visits", headers=fresh).json()["total"] == 2


def test_code_is_case_and_space_insensitive(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str]
) -> None:
    code = str(make_member(client, staff)["member_code"])
    assert scan(client, kiosk, f"  {code.lower()} ")["result"] == "check_in"


def test_number_only_code_uses_prefix(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str]
) -> None:
    make_member(client, staff)  # LEO0001
    r = scan(client, kiosk, "1")
    assert r["result"] == "check_in"
    assert r["member"]["code"] == "LEO0001"  # type: ignore[index]
    assert scan(client, kiosk, "77")["reason"] == "NOT_FOUND"


def test_forgotten_checkout_is_auto_closed_next_day(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str], clock: FixedClock
) -> None:
    code = str(make_member(client, staff)["member_code"])
    scan(client, kiosk, code)  # 07:00, never checks out
    clock.at += timedelta(days=1)  # laptop was off overnight
    r = scan(client, kiosk, code)
    assert r["result"] == "check_in"  # a new visit, not a check-out of yesterday's
    day1 = clock.at - timedelta(days=1)
    fresh = _login(client, "desk@leo.in", "deskpass1")
    visits = client.get(
        "/api/visits", params={"from": "2026-12-11", "to": "2026-12-11"}, headers=fresh
    ).json()["items"]
    assert visits[0]["check_out_source"] == "auto"
    assert visits[0]["check_out_at"].startswith(
        local_to_utc(day1.date(), time(21, 0)).strftime("%Y-%m-%dT%H:%M")
    )


def test_expired_member_can_still_check_out(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str], clock: FixedClock
) -> None:
    m = make_member(client, staff, days_left=0)  # last day
    code = str(m["member_code"])
    scan(client, kiosk, code)
    clock.at += timedelta(hours=1)
    assert scan(client, kiosk, code)["result"] == "check_out"


def test_renewing_expired_member_allows_entry(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str]
) -> None:
    m = make_member(client, staff, days_left=-3)
    code = str(m["member_code"])
    assert scan(client, kiosk, code)["result"] == "denied"
    plans = client.get("/api/plans", headers=staff).json()
    r = client.post(f"/api/members/{m['id']}/renew", json={"plan_id": plans[0]["id"]},
                    headers=staff)  # fmt: skip
    assert r.json()["membership"]["status"] == "ACTIVE"
    assert scan(client, kiosk, code)["result"] == "check_in"


def test_kiosk_requires_valid_token(client: TestClient, admin: dict[str, str]) -> None:
    assert client.post("/api/kiosk/scan", json={"member_code": "X"}).status_code == 401
    bad = {"X-Kiosk-Token": "wrong"}
    assert client.post("/api/kiosk/scan", json={"member_code": "X"}, headers=bad).status_code == 401
    created = client.post("/api/kiosk-devices", json={}, headers=admin).json()
    tok = {"X-Kiosk-Token": created["token"]}
    assert client.get("/api/kiosk/config", headers=tok).status_code == 200
    client.delete(f"/api/kiosk-devices/{created['id']}", headers=admin)
    assert client.get("/api/kiosk/config", headers=tok).status_code == 401


def test_kiosk_token_cannot_reach_staff_api(client: TestClient, kiosk: dict[str, str]) -> None:
    assert client.get("/api/members", headers=kiosk).status_code == 401
    assert client.get("/api/dashboard", headers=kiosk).status_code == 401


def test_kiosk_rate_limit(client: TestClient, kiosk: dict[str, str]) -> None:
    codes = [
        client.post("/api/kiosk/scan", json={"member_code": "X"}, headers=kiosk).status_code
        for _ in range(31)
    ]
    assert codes[-1] == 429
