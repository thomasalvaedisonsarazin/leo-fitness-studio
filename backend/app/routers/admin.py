"""Settings, clock confirmation, backups and biometric door devices."""

import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.door import get_adapter, sync_all
from app.clock import local_today, now_utc
from app.database import get_db
from app.dependencies import forbid_in_demo, get_current_user, require_admin
from app.exceptions import BadRequestError, NotFoundError
from app.models import AccessDevice, GymSettings, Member
from app.schemas import AccessDeviceIn, AccessDeviceOut, ScanOut, SettingsIn, SettingsOut
from app.services import backup_service
from app.services.scan_service import scan
from app.services.settings_service import get_gym_settings

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/settings", response_model=SettingsOut, dependencies=[Depends(get_current_user)])
def read_settings(db: Session = Depends(get_db)) -> GymSettings:
    return get_gym_settings(db)


@router.put(
    "/settings",
    response_model=SettingsOut,
    dependencies=[Depends(require_admin), Depends(forbid_in_demo)],
)
def write_settings(body: SettingsIn, db: Session = Depends(get_db)) -> GymSettings:
    if body.urgent_days >= body.soon_days:
        raise BadRequestError("The 'urgent' days must be fewer than the 'due soon' days")
    gs = get_gym_settings(db)
    for k, v in body.model_dump().items():
        setattr(gs, k, v)
    db.commit()
    return gs


@router.post(
    "/settings/clock-ok", response_model=SettingsOut, dependencies=[Depends(get_current_user)]
)
def confirm_clock(db: Session = Depends(get_db)) -> GymSettings:
    gs = get_gym_settings(db)
    gs.clock_confirmed_at = now_utc()
    db.commit()
    return gs


@router.post("/backup/run", dependencies=[Depends(require_admin), Depends(forbid_in_demo)])
def run_backup(db: Session = Depends(get_db)) -> dict[str, object]:
    return backup_service.run_backup(db)


@router.get("/backup/download", dependencies=[Depends(require_admin), Depends(forbid_in_demo)])
def download_backup(tasks: BackgroundTasks) -> FileResponse:
    tmp = Path(tempfile.mkdtemp()) / f"leo-{local_today().isoformat()}.db"
    backup_service.snapshot(tmp)
    tasks.add_task(tmp.unlink, missing_ok=True)
    return FileResponse(tmp, filename=tmp.name, media_type="application/octet-stream")


# ---------- biometric door devices (Phase 2 adapter; mock today) ----------
@router.get("/devices", response_model=list[AccessDeviceOut], dependencies=[Depends(require_admin)])
def list_access_devices(db: Session = Depends(get_db)) -> list[AccessDevice]:
    return list(db.scalars(select(AccessDevice).order_by(AccessDevice.name)))


@router.post(
    "/devices",
    response_model=AccessDeviceOut,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_access_device(body: AccessDeviceIn, db: Session = Depends(get_db)) -> AccessDevice:
    d = AccessDevice(**body.model_dump())
    db.add(d)
    db.commit()
    return d


@router.put(
    "/devices/{device_id}", response_model=AccessDeviceOut, dependencies=[Depends(require_admin)]
)
def update_access_device(
    device_id: int, body: AccessDeviceIn, db: Session = Depends(get_db)
) -> AccessDevice:
    d = db.get(AccessDevice, device_id)
    if d is None:
        raise NotFoundError("Device")
    for k, v in body.model_dump().items():
        setattr(d, k, v)
    db.commit()
    return d


@router.post("/devices/sync", dependencies=[Depends(require_admin)])
def sync_devices(db: Session = Depends(get_db)) -> dict[str, int]:
    return {"members_synced": sync_all(db)}


@router.post("/devices/{device_id}/events", response_model=ScanOut)
def device_event(
    device_id: int,
    payload: dict[str, str],
    db: Session = Depends(get_db),
    _user: object = Depends(require_admin),
) -> ScanOut:
    """Door punch -> same check-in/out rule as the kiosk.

    Phase 1: admin-authenticated, used with the mock adapter for testing. The real
    device adapter will authenticate the device itself (serial + shared secret).
    """
    d = db.get(AccessDevice, device_id)
    if d is None or not d.is_active:
        raise NotFoundError("Device")
    event = get_adapter(d.vendor).parse_event(payload)
    member = db.scalar(select(Member).where(Member.biometric_user_id == event.biometric_user_id))
    d.last_seen_at = now_utc()
    code = member.member_code if member else f"BIO:{event.biometric_user_id}"
    r = scan(db, code, source="biometric", device_id=d.id)
    return ScanOut(
        result=r.result,
        reason=r.reason,
        title=r.title,
        message=r.message,
        colour=r.colour,
        time=r.time,
        status=r.status,
        days_left=r.days_left,
        end_date=r.end_date,
    )
