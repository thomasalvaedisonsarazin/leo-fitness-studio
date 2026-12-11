from datetime import date, timedelta

import pytest

from app.services.membership_status import Status, membership_status

TODAY = date(2026, 12, 11)


@pytest.mark.parametrize(
    ("days_left", "expected", "allowed"),
    [
        (16, Status.ACTIVE, True),
        (15, Status.DUE_SOON, True),
        (8, Status.DUE_SOON, True),
        (7, Status.DUE_URGENT, True),
        (1, Status.DUE_URGENT, True),
        (0, Status.DUE_URGENT, True),  # end date is inclusive: last day still allowed
        (-1, Status.EXPIRED, False),
        (-200, Status.EXPIRED, False),
    ],
)
def test_boundaries(days_left: int, expected: Status, allowed: bool) -> None:
    res = membership_status("active", TODAY + timedelta(days=days_left), TODAY)
    assert res.status == expected
    assert res.allowed is allowed
    assert res.days_left == days_left


def test_colours() -> None:
    assert membership_status("active", TODAY + timedelta(30), TODAY).colour == "active"
    assert membership_status("active", TODAY + timedelta(10), TODAY).colour == "soon"
    assert membership_status("active", TODAY + timedelta(3), TODAY).colour == "urgent"
    assert membership_status("active", TODAY - timedelta(3), TODAY).colour == "denied"


@pytest.mark.parametrize(
    ("member_status", "expected"), [("frozen", Status.FROZEN), ("inactive", Status.INACTIVE)]
)
def test_staff_overrides_deny_even_with_live_plan(member_status: str, expected: Status) -> None:
    res = membership_status(member_status, TODAY + timedelta(100), TODAY)
    assert res.status == expected
    assert res.allowed is False


def test_no_plan() -> None:
    res = membership_status("active", None, TODAY)
    assert res.status == Status.NO_PLAN
    assert res.allowed is False
    assert res.days_left is None


def test_custom_thresholds() -> None:
    assert (
        membership_status(
            "active", TODAY + timedelta(20), TODAY, soon_days=30, urgent_days=10
        ).status
        == Status.DUE_SOON
    )
    assert (
        membership_status(
            "active", TODAY + timedelta(10), TODAY, soon_days=30, urgent_days=10
        ).status
        == Status.DUE_URGENT
    )
