from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import settings


@pytest.fixture
def demo_on() -> Iterator[None]:
    settings.DEMO_MODE = True
    yield
    settings.DEMO_MODE = False


def test_demo_blocks_lockout_actions(
    client: TestClient, admin: dict[str, str], demo_on: None
) -> None:
    me = client.get("/auth/me", headers=admin).json()
    blocked = [
        client.post("/auth/change-password", headers=admin,
                    json={"current_password": "ownerpass1", "new_password": "hijacked1"}),
        client.put(f"/api/users/{me['id']}", headers=admin, json={"password": "hijacked1"}),
        client.post("/api/users", headers=admin,
                    json={"email": "x@y.in", "full_name": "X", "password": "password1"}),
        client.post("/api/backup/run", headers=admin),
        client.get("/api/backup/download", headers=admin),
    ]  # fmt: skip
    assert [r.status_code for r in blocked] == [403] * 5
    s = client.get("/api/settings", headers=admin).json()
    body = {k: s[k] for k in ("gym_name", "soon_days", "urgent_days", "auto_checkout_time",
                              "duplicate_window_seconds", "popup_seconds", "member_code_prefix",
                              "staff_idle_lock_minutes")}  # fmt: skip
    assert client.put("/api/settings", json=body, headers=admin).status_code == 403
    # normal front-desk work still works in the demo
    assert client.get("/api/members", headers=admin).status_code == 200
    info = client.get("/api/demo/info").json()
    assert info["kiosk_token"] == "demo-kiosk-token"


def test_demo_info_hidden_outside_demo(client: TestClient) -> None:
    assert client.get("/api/demo/info").status_code == 404
