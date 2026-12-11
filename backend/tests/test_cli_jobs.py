from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import cli, jobs
from app.clock import FixedClock
from app.models import User, Visit
from tests.conftest import make_member


def test_cli_create_admin_and_reset_password(db: Session) -> None:
    cli.main(["create-admin", "--email", "Boss@Leo.in", "--name", "Boss",
              "--password", "bosspass1", "--pin", "4321"])  # fmt: skip
    u = db.scalar(select(User).where(User.email == "boss@leo.in"))
    assert u is not None and u.role == "admin" and u.pin_hash
    with pytest.raises(SystemExit):
        cli.main(["create-admin", "--email", "boss@leo.in", "--name", "X", "--password", "x" * 8])
    with pytest.raises(SystemExit):
        cli.main(["create-admin", "--email", "a@b.in", "--name", "X", "--password", "short"])
    cli.main(["reset-password", "--email", "boss@leo.in", "--password", "newpass12"])
    with pytest.raises(SystemExit):
        cli.main(["reset-password", "--email", "ghost@leo.in", "--password", "newpass12"])
    cli.main(["seed-defaults"])


def test_cli_backup(capsys: pytest.CaptureFixture[str]) -> None:
    cli.main(["backup"])
    assert "leo-" in capsys.readouterr().out


def test_cli_restore_missing_file(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        cli.main(["restore", str(tmp_path / "nope.db")])


def test_jobs_auto_checkout_and_catchup(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str], clock: FixedClock,
    db: Session,
) -> None:  # fmt: skip
    m = make_member(client, staff)
    client.post("/api/kiosk/scan", json={"member_code": m["member_code"]}, headers=kiosk)
    clock.at += timedelta(hours=15)  # 22:00 the same day
    jobs.run_startup_catchup()
    v = db.scalar(select(Visit))
    assert v is not None and v.check_out_source == "auto"
    jobs.job_door_sync()
    jobs.job_demo_reset()


def test_late_checkin_not_closed_same_night(
    client: TestClient, staff: dict[str, str], kiosk: dict[str, str], clock: FixedClock,
    db: Session,
) -> None:  # fmt: skip
    m = make_member(client, staff)
    clock.at += timedelta(hours=14, minutes=40)  # 21:40, after the 21:00 cut-off
    client.post("/api/kiosk/scan", json={"member_code": m["member_code"]}, headers=kiosk)
    clock.at += timedelta(minutes=10)
    jobs.job_auto_checkout()
    assert db.scalar(select(Visit)).check_out_at is None  # type: ignore[union-attr]
    clock.at += timedelta(hours=10)  # next morning
    jobs.job_auto_checkout()
    db.expire_all()
    assert db.scalar(select(Visit)).check_out_source == "auto"  # type: ignore[union-attr]
