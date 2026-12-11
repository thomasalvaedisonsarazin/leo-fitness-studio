from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.conftest import make_member, plan_id

TODAY = date(2026, 12, 11)


def test_login_wrong_password_and_rate_limit(client: TestClient) -> None:
    bad = {"email": "owner@leo.in", "password": "nope-nope"}
    codes = [client.post("/auth/login", json=bad).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5
    assert codes[5] == 429


def test_refresh_rotates_and_logout(client: TestClient) -> None:
    tokens = client.post(
        "/auth/login", json={"email": "owner@leo.in", "password": "ownerpass1"}
    ).json()
    r1 = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r1.status_code == 200
    # old refresh token is single-use
    again = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert again.status_code == 401
    new_rt = r1.json()["refresh_token"]
    assert client.post("/auth/logout", json={"refresh_token": new_rt}).status_code == 204
    assert client.post("/auth/refresh", json={"refresh_token": new_rt}).status_code == 401


def test_pin_login(client: TestClient) -> None:
    r = client.post("/auth/pin-login", json={"pin": "5678"})
    assert r.status_code == 200
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.json()["email"] == "desk@leo.in"
    assert client.post("/auth/pin-login", json={"pin": "0000"}).status_code == 401
    assert client.post("/auth/pin-login", json={"pin": "12"}).status_code == 422


def test_pins_must_be_unique(client: TestClient, admin: dict[str, str]) -> None:
    body = {"email": "new@leo.in", "full_name": "New", "password": "password1", "pin": "1234"}
    assert client.post("/api/users", json=body, headers=admin).status_code == 409


def test_staff_cannot_manage_users_or_settings(client: TestClient, staff: dict[str, str]) -> None:
    assert client.get("/api/users", headers=staff).status_code == 403
    s = client.get("/api/settings", headers=staff).json()
    assert client.put("/api/settings", json=s, headers=staff).status_code == 403


def test_admin_cannot_lock_self_out(client: TestClient, admin: dict[str, str]) -> None:
    me = client.get("/auth/me", headers=admin).json()
    r = client.put(f"/api/users/{me['id']}", json={"is_active": False}, headers=admin)
    assert r.status_code == 400


def test_member_codes_auto_increment_and_unique(client: TestClient, staff: dict[str, str]) -> None:
    a = make_member(client, staff, name="A One")
    b = make_member(client, staff, name="B Two")
    assert (a["member_code"], b["member_code"]) == ("LEO0001", "LEO0002")
    dup = client.post(
        "/api/members",
        json={"full_name": "C", "phone": "99999", "member_code": "leo0001"},
        headers=staff,
    )
    assert dup.status_code == 409


def test_manual_member_code_kept(client: TestClient, staff: dict[str, str]) -> None:
    m = make_member(client, staff, member_code="g-77", days_left=None)
    assert m["member_code"] == "G-77"


def test_early_renewal_extends_from_current_end(client: TestClient, staff: dict[str, str]) -> None:
    m = make_member(client, staff, days_left=10)
    r = client.post(
        f"/api/members/{m['id']}/renew",
        json={"plan_id": plan_id(client, staff, "3 Months"), "amount_paid_inr": 9500},
        headers=staff,
    ).json()
    # 10 days left + 90 more, with no days lost
    assert r["current_end_date"] == (TODAY + timedelta(days=100)).isoformat()
    detail = client.get(f"/api/members/{m['id']}", headers=staff).json()
    assert len(detail["memberships"]) == 2
    assert detail["memberships"][0]["plan_name"] == "3 Months"


def test_late_renewal_starts_today(client: TestClient, staff: dict[str, str]) -> None:
    m = make_member(client, staff, days_left=-20)
    r = client.post(
        f"/api/members/{m['id']}/renew",
        json={"plan_id": plan_id(client, staff)},
        headers=staff,
    ).json()
    assert r["current_end_date"] == (TODAY + timedelta(days=29)).isoformat()


def test_admin_can_fix_or_delete_a_membership(
    client: TestClient, admin: dict[str, str], staff: dict[str, str]
) -> None:
    m = make_member(client, staff, days_left=10)
    ms = client.get(f"/api/members/{m['id']}", headers=staff).json()["memberships"][0]
    body = {"start_date": "2026-12-01", "end_date": "2027-01-31"}
    assert client.put(f"/api/memberships/{ms['id']}", json=body, headers=staff).status_code == 403
    r = client.put(f"/api/memberships/{ms['id']}", json=body, headers=admin).json()
    assert r["current_end_date"] == "2027-01-31"
    r = client.delete(f"/api/memberships/{ms['id']}", headers=admin).json()
    assert r["current_end_date"] is None
    assert r["membership"]["status"] == "NO_PLAN"


def test_list_filters_by_status_and_search(client: TestClient, staff: dict[str, str]) -> None:
    make_member(client, staff, name="Active Arun", days_left=40)
    make_member(client, staff, name="Soon Sita", days_left=12)
    make_member(client, staff, name="Urgent Usha", days_left=3)
    make_member(client, staff, name="Expired Eswar", days_left=-2)

    def names(**params: str) -> list[str]:
        r = client.get("/api/members", params=params, headers=staff).json()
        return [m["full_name"] for m in r["items"]]

    assert names(status="ACTIVE") == ["Active Arun"]
    assert names(status="DUE_SOON") == ["Soon Sita"]
    assert names(status="DUE_URGENT") == ["Urgent Usha"]
    assert names(status="EXPIRED") == ["Expired Eswar"]
    assert names(status="LIVE") == ["Active Arun", "Soon Sita", "Urgent Usha"]
    assert names(search="usha") == ["Urgent Usha"]
    assert client.get("/api/members", params={"status": "BOGUS"}, headers=staff).status_code == 400


def test_soft_delete_hides_member(
    client: TestClient, admin: dict[str, str], staff: dict[str, str]
) -> None:
    m = make_member(client, staff)
    assert client.delete(f"/api/members/{m['id']}", headers=staff).status_code == 403
    assert client.delete(f"/api/members/{m['id']}", headers=admin).status_code == 204
    assert client.get("/api/members", headers=staff).json()["total"] == 0
    inactive = client.get("/api/members", params={"status": "INACTIVE"}, headers=staff).json()
    assert inactive["total"] == 1


def test_photo_upload_and_kiosk_photo(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str]
) -> None:
    import io

    from PIL import Image

    m = make_member(client, staff)
    buf = io.BytesIO()
    Image.new("RGB", (900, 600), (200, 30, 30)).save(buf, "PNG")
    r = client.post(
        f"/api/members/{m['id']}/photo",
        files={"file": ("me.png", buf.getvalue(), "image/png")},
        headers=staff,
    )
    assert r.status_code == 200 and r.json()["has_photo"] is True
    photo = client.get(f"/api/members/{m['id']}/photo", headers=staff)
    assert photo.headers["content-type"] == "image/jpeg"
    assert max(Image.open(io.BytesIO(photo.content)).size) == 400
    scan = client.post(
        "/api/kiosk/scan", json={"member_code": m["member_code"]}, headers=kiosk
    ).json()
    assert scan["member"]["photo"].startswith("data:image/jpeg;base64,")
    bad = client.post(
        f"/api/members/{m['id']}/photo",
        files={"file": ("x.png", b"not an image", "image/png")},
        headers=staff,
    )
    assert bad.status_code == 400


def test_plans_admin_only_and_unique(
    client: TestClient, admin: dict[str, str], staff: dict[str, str]
) -> None:
    body = {"name": "Student 1 Month", "duration_days": 30, "price_inr": 2500}
    assert client.post("/api/plans", json=body, headers=staff).status_code == 403
    p = client.post("/api/plans", json=body, headers=admin).json()
    assert client.post("/api/plans", json=body, headers=admin).status_code == 409
    body["is_active"] = False  # type: ignore[assignment]
    assert (
        client.put(f"/api/plans/{p['id']}", json=body, headers=admin).json()["is_active"] is False
    )
