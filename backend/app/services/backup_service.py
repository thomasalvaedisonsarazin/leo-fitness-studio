"""Local daily backups, plus a copy to a USB drive that has a LEO-BACKUP folder.

The gym has one laptop and no internet: the USB copy is the only protection if the
laptop is lost or broken.
"""

import logging
import shutil
import sqlite3
import string
from pathlib import Path

from sqlalchemy.orm import Session

from app.clock import local_today, now_utc
from app.config import settings
from app.services.settings_service import get_gym_settings

log = logging.getLogger(__name__)


def sqlite_db_path() -> Path | None:
    url = settings.database_url
    if not url.startswith("sqlite:///") or ":memory:" in url:
        return None
    return Path(url.removeprefix("sqlite:///"))


def snapshot(dest: Path) -> Path:
    """Consistent copy of the live database (SQLite online-backup API, safe while running)."""
    src_path = sqlite_db_path()
    if src_path is None:
        raise RuntimeError("Backups are only supported for the SQLite database")
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(src_path)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return dest


def find_usb_backup_dirs() -> list[Path]:
    found: list[Path] = []
    for letter in string.ascii_uppercase[3:]:  # D: .. Z:
        p = Path(f"{letter}:/") / settings.USB_BACKUP_MARKER
        try:
            if p.is_dir():
                found.append(p)
        except OSError:
            continue
    return found


def prune(folder: Path, keep: int) -> None:
    files = sorted(folder.glob("leo-*.db"))
    for old in files[:-keep] if keep > 0 else []:
        old.unlink(missing_ok=True)


def run_backup(db: Session) -> dict[str, object]:
    name = f"leo-{local_today().isoformat()}.db"
    local = snapshot(settings.BACKUP_DIR / name)
    prune(settings.BACKUP_DIR, settings.BACKUP_KEEP)
    gs = get_gym_settings(db)
    gs.last_backup_at = now_utc()
    usb_copies: list[str] = []
    for usb in find_usb_backup_dirs():
        try:
            shutil.copy2(local, usb / name)
            prune(usb, settings.BACKUP_KEEP)
            usb_copies.append(str(usb))
        except OSError as exc:
            log.warning("USB backup to %s failed: %s", usb, exc)
    if usb_copies:
        gs.last_usb_backup_at = now_utc()
    db.commit()
    log.info("Backup written to %s (USB: %s)", local, usb_copies or "none")
    return {"file": str(local), "usb": usb_copies}
