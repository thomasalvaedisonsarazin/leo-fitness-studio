"""THE membership rule. Kiosk, door devices and admin lists all call this.

The membership is live through its end date (inclusive):
    days_left = end_date - today
    days_left < 0                  -> EXPIRED     (deny, red)
    0 <= days_left <= urgent_days  -> DUE_URGENT  (allow, bright orange)
    days_left <= soon_days         -> DUE_SOON    (allow, light orange)
    otherwise                      -> ACTIVE      (allow, green)
Staff overrides (inactive, frozen) and "no plan yet" are checked first and deny.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Status(StrEnum):
    ACTIVE = "ACTIVE"
    DUE_SOON = "DUE_SOON"
    DUE_URGENT = "DUE_URGENT"
    EXPIRED = "EXPIRED"
    FROZEN = "FROZEN"
    INACTIVE = "INACTIVE"
    NO_PLAN = "NO_PLAN"


COLOURS: dict[Status, str] = {
    Status.ACTIVE: "active",
    Status.DUE_SOON: "soon",
    Status.DUE_URGENT: "urgent",
    Status.EXPIRED: "denied",
    Status.FROZEN: "denied",
    Status.INACTIVE: "denied",
    Status.NO_PLAN: "denied",
}

ALLOWED = {Status.ACTIVE, Status.DUE_SOON, Status.DUE_URGENT}


@dataclass(frozen=True)
class StatusResult:
    status: Status
    allowed: bool
    days_left: int | None
    end_date: date | None
    colour: str


def membership_status(
    member_status: str,
    current_end: date | None,
    today: date,
    soon_days: int = 15,
    urgent_days: int = 7,
) -> StatusResult:
    if member_status == "inactive":
        st = Status.INACTIVE
    elif member_status == "frozen":
        st = Status.FROZEN
    elif current_end is None:
        st = Status.NO_PLAN
    else:
        days = (current_end - today).days
        if days < 0:
            st = Status.EXPIRED
        elif days <= urgent_days:
            st = Status.DUE_URGENT
        elif days <= soon_days:
            st = Status.DUE_SOON
        else:
            st = Status.ACTIVE
    days_left = (current_end - today).days if current_end is not None else None
    return StatusResult(
        status=st,
        allowed=st in ALLOWED,
        days_left=days_left,
        end_date=current_end,
        colour=COLOURS[st],
    )
