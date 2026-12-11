from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import new_token, sha256
from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user, get_kiosk_device, kiosk_limiter, require_admin
from app.exceptions import NotFoundError
from app.models import KioskDevice
from app.schemas import (
    KioskConfigOut,
    KioskDeviceCreated,
    KioskDeviceIn,
    KioskDeviceOut,
    ScanIn,
    ScanMember,
    ScanOut,
)
from app.services.scan_service import photo_data_url, scan
from app.services.settings_service import get_gym_settings

router = APIRouter(tags=["kiosk"])


@router.post("/api/kiosk/scan", response_model=ScanOut)
def kiosk_scan(
    body: ScanIn,
    device: KioskDevice = Depends(get_kiosk_device),
    db: Session = Depends(get_db),
) -> ScanOut:
    kiosk_limiter.check(f"kiosk:{device.id}")
    r = scan(db, body.member_code, source="kiosk", device_id=device.id)
    member = None
    if r.member is not None:
        photo = photo_data_url(r.member) if r.result in ("check_in", "check_out") else None
        member = ScanMember(name=r.member.full_name, code=r.member.member_code, photo=photo)
    return ScanOut(
        result=r.result,
        reason=r.reason,
        title=r.title,
        message=r.message,
        colour=r.colour,
        time=r.time,
        member=member,
        status=r.status,
        days_left=r.days_left,
        end_date=r.end_date,
    )


@router.get("/api/kiosk/config", response_model=KioskConfigOut)
def kiosk_config(
    device: KioskDevice = Depends(get_kiosk_device), db: Session = Depends(get_db)
) -> KioskConfigOut:
    gs = get_gym_settings(db)
    return KioskConfigOut(
        gym_name=gs.gym_name,
        popup_seconds=gs.popup_seconds,
        device_name=device.name,
        demo_mode=settings.DEMO_MODE,
    )


@router.get(
    "/api/kiosk-devices",
    response_model=list[KioskDeviceOut],
    dependencies=[Depends(require_admin)],
)
def list_devices(db: Session = Depends(get_db)) -> list[KioskDevice]:
    return list(db.scalars(select(KioskDevice).order_by(KioskDevice.created_at.desc())))


@router.post(
    "/api/kiosk-devices",
    response_model=KioskDeviceCreated,
    status_code=201,
    dependencies=[Depends(get_current_user)],
)
def create_device(body: KioskDeviceIn, db: Session = Depends(get_db)) -> KioskDeviceCreated:
    """Register this browser as a kiosk. Any staff member may do this at the front desk."""
    token = new_token()
    d = KioskDevice(name=body.name, token_hash=sha256(token))
    db.add(d)
    db.commit()
    return KioskDeviceCreated(**KioskDeviceOut.model_validate(d).model_dump(), token=token)


@router.delete(
    "/api/kiosk-devices/{device_id}", status_code=204, dependencies=[Depends(require_admin)]
)
def revoke_device(device_id: int, db: Session = Depends(get_db)) -> None:
    d = db.get(KioskDevice, device_id)
    if d is None:
        raise NotFoundError("Kiosk device")
    d.is_active = False
    db.commit()
