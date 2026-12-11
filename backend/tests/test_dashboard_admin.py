from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.adapters.door import _ADAPTERS, MockDoorAdapter
from app.clock import FixedClock
from app.config import settings
from app.routers.visits import csv_safe
from app.services import backup_service
from app.services.seed import reset_demo, seed_demo
from tests.conftest import make_member


def scan(client: TestClient, kiosk: dict[str, str], code: object) -> dict[str, object]:
    return client.post("/api/kiosk/scan", json={"member_code": code}, headers=kiosk).json()  # type: ignore[no-any-return]


def test_dashboard_lists(client: TestClient, staff: dict[str, str], kiosk: dict[str, str]) -> None:
    inside = make_member(client, staff, name="Inside Indu", days_left=50)
    make_member(client, staff, name="Soon Sita", days_left=12)
    make_member(client, staff, name="Urgent Usha", days_left=3)
    expired = make_member(client, staff, name="Expired Eswar", days_left=-2)
    scan(client, kiosk, inside["member_code"])
    scan(client, kiosk, expired["member_code"])

    d = client.get("/api/dashboard", headers=staff).json()
    assert [v["member_name"] for v in d["inside_now"]] == ["Inside Indu"]
    assert d["today_checkins"] == 1
    assert [x["full_name"] for x in d["due_soon"]] == ["Soon Sita"]
    assert [x["full_name"] for x in d["due_urgent"]] == ["Urgent Usha"]
    assert [x["full_name"] for x in d["expired_recent"]] == ["Expired Eswar"]
    assert d["denied_today"][0]["member_name"] == "Expired Eswar"
    assert d["live_members"] == 3 and d["total_members"] == 4
    assert d["usb_backup_overdue"] is True
    assert d["clock_warning"] is None


def test_clock_backwards_warning(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str], clock: FixedClock
) -> None:
    m = make_member(client, staff)
    scan(client, kiosk, m["member_code"])
    clock.at -= timedelta(days=2)
    assert (
        "gone back in time" in client.get("/api/dashboard", headers=staff).json()["clock_warning"]
    )


def test_clock_ok(client: TestClient, staff: dict[str, str]) -> None:
    r = client.post("/api/settings/clock-ok", headers=staff)
    assert r.json()["clock_confirmed_at"] is not None


def test_staff_checkout(client: TestClient, staff: dict[str, str], kiosk: dict[str, str]) -> None:
    m = make_member(client, staff)
    scan(client, kiosk, m["member_code"])
    vid = client.get("/api/dashboard", headers=staff).json()["inside_now"][0]["id"]
    r = client.post(f"/api/visits/{vid}/checkout", headers=staff)
    assert r.json()["check_out_source"] == "staff"
    assert client.post(f"/api/visits/{vid}/checkout", headers=staff).status_code == 400


def test_csv_export(client: TestClient, staff: dict[str, str], kiosk: dict[str, str]) -> None:
    m = make_member(client, staff, name="=cmd|calc")
    scan(client, kiosk, m["member_code"])
    r = client.get("/api/visits/export.csv", headers=staff)
    assert r.headers["content-type"].startswith("text/csv")
    text = r.content.decode("utf-8-sig")
    assert "Member ID,Name,Check in" in text
    assert "'=cmd|calc" in text  # formula injection neutralised
    assert "12:30" not in text and "07:00" in text  # shown in IST
    assert csv_safe("+1") == "'+1" and csv_safe("Ravi") == "Ravi"
    bad = client.get("/api/visits", params={"from": "2026-12-11", "to": "2026-12-01"},
                     headers=staff)  # fmt: skip
    assert bad.status_code == 400


def test_settings_update_and_validation(client: TestClient, admin: dict[str, str]) -> None:
    s = client.get("/api/settings", headers=admin).json()
    body = {k: s[k] for k in (
        "gym_name", "soon_days", "urgent_days", "auto_checkout_time",
        "duplicate_window_seconds", "popup_seconds", "member_code_prefix",
        "staff_idle_lock_minutes",
    )}  # fmt: skip
    body["soon_days"] = 20
    assert client.put("/api/settings", json=body, headers=admin).json()["soon_days"] == 20
    body["urgent_days"] = 25
    assert client.put("/api/settings", json=body, headers=admin).status_code == 400
    body["urgent_days"], body["auto_checkout_time"] = 7, "25:00"
    assert client.put("/api/settings", json=body, headers=admin).status_code == 422


def test_backup_snapshot_and_usb(db: Session, tmp_path: Path, monkeypatch: object) -> None:
    usb = tmp_path / "USB" / "LEO-BACKUP"
    usb.mkdir(parents=True)
    monkeypatch.setattr(backup_service, "find_usb_backup_dirs", lambda: [usb])  # type: ignore[attr-defined]
    result = backup_service.run_backup(db)
    assert Path(str(result["file"])).is_file()
    assert len(list(usb.glob("leo-*.db"))) == 1
    for i in range(35):
        (settings.BACKUP_DIR / f"leo-2025-01-{i:02d}.db").write_bytes(b"x")
    backup_service.prune(settings.BACKUP_DIR, 30)
    assert len(list(settings.BACKUP_DIR.glob("leo-*.db"))) == 30


def test_backup_endpoints(client: TestClient, admin: dict[str, str], staff: dict[str, str]) -> None:
    assert client.post("/api/backup/run", headers=staff).status_code == 403
    assert client.post("/api/backup/run", headers=admin).status_code == 200
    r = client.get("/api/backup/download", headers=admin)
    assert r.status_code == 200 and r.content[:15] == b"SQLite format 3"


def test_door_sync_and_events(
    client: TestClient, admin: dict[str, str], staff: dict[str, str]
) -> None:
    mock = MockDoorAdapter()
    _ADAPTERS["mock"] = mock
    dev = client.post("/api/devices", json={"name": "Main door"}, headers=admin).json()
    live = make_member(client, staff, name="Live L", biometric_user_id="101")
    gone = make_member(client, staff, name="Gone G", days_left=-1, biometric_user_id="102")
    assert ("enable", live["id"], (client.get(f"/api/members/{live['id']}", headers=staff)
            .json()["current_end_date"])) in mock.calls  # fmt: skip
    assert ("disable", gone["id"], "") in mock.calls
    assert client.post("/api/devices/sync", headers=admin).json() == {"members_synced": 2}

    r = client.post(f"/api/devices/{dev['id']}/events", json={"user_id": "101"}, headers=admin)
    assert r.json()["result"] == "check_in"
    r = client.post(f"/api/devices/{dev['id']}/events", json={"user_id": "102"}, headers=admin)
    assert r.json()["result"] == "denied"
    r = client.post(f"/api/devices/{dev['id']}/events", json={"user_id": "999"}, headers=admin)
    assert r.json()["reason"] == "NOT_FOUND"


def test_health(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "healthy"


def test_spa_fallback_without_build(client: TestClient) -> None:
    assert client.get("/dashboard").status_code == 503
    assert client.get("/api/nothing-here").status_code == 404


def test_demo_seed_and_reset(db: Session) -> None:
    reset_demo(db)  # wipes the test users too, then seeds demo users
    from sqlalchemy import func, select

    from app.models import Member, Visit

    assert db.scalar(select(func.count()).select_from(Member)) == 22
    assert (db.scalar(select(func.count()).select_from(Visit)) or 0) > 50
    seed_demo  # noqa: B018 - imported for coverage of the public API
