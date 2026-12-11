"""Fingerprint / face door adapters (Phase 2).

The app is the source of truth. Each device keeps every member enrolled, and the
app enables live members (until their end date) and disables everyone else, so the
door still refuses expired members if this laptop is switched off.

Phase 1 ships the interface and a mock. A real adapter (e.g. ZKTeco/eSSL over a
LAN cable) is added once the client confirms the device model.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AccessDevice, Member
from app.services.membership_service import status_of


@dataclass
class DoorEvent:
    biometric_user_id: str


class DoorAdapter(Protocol):
    def enable_user(self, device: AccessDevice, member: Member, valid_until: date) -> None: ...
    def disable_user(self, device: AccessDevice, member: Member) -> None: ...
    def parse_event(self, payload: dict[str, str]) -> DoorEvent: ...


@dataclass
class MockDoorAdapter:
    calls: list[tuple[str, int, str]] = field(default_factory=list)

    def enable_user(self, device: AccessDevice, member: Member, valid_until: date) -> None:
        self.calls.append(("enable", member.id, valid_until.isoformat()))

    def disable_user(self, device: AccessDevice, member: Member) -> None:
        self.calls.append(("disable", member.id, ""))

    def parse_event(self, payload: dict[str, str]) -> DoorEvent:
        return DoorEvent(biometric_user_id=str(payload["user_id"]))


_ADAPTERS: dict[str, DoorAdapter] = {"mock": MockDoorAdapter()}


def get_adapter(vendor: str) -> DoorAdapter:
    return _ADAPTERS.get(vendor, _ADAPTERS["mock"])


def sync_member(db: Session, member: Member) -> None:
    """Push one member's live/not-live state to every active door device."""
    if not member.biometric_user_id:
        return
    res = status_of(db, member)
    for device in db.scalars(select(AccessDevice).where(AccessDevice.is_active.is_(True))):
        adapter = get_adapter(device.vendor)
        if res.allowed and res.end_date is not None:
            adapter.enable_user(device, member, res.end_date)
        else:
            adapter.disable_user(device, member)


def sync_all(db: Session) -> int:
    members = list(db.scalars(select(Member).where(Member.biometric_user_id.is_not(None))))
    for m in members:
        sync_member(db, m)
    return len(members)
