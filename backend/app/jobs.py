"""In-process scheduled jobs (APScheduler), all in gym local time."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.adapters.door import sync_all
from app.clock import LOCAL_TZ, local_today
from app.config import settings
from app.database import SessionLocal
from app.services import backup_service
from app.services.scan_service import close_stale_visits
from app.services.seed import reset_demo
from app.services.settings_service import get_gym_settings, parse_hhmm

log = logging.getLogger(__name__)


def job_auto_checkout() -> None:
    with SessionLocal() as db:
        n = close_stale_visits(db)
        db.commit()
        if n:
            log.info("Auto-checked-out %d visit(s)", n)


def job_backup() -> None:
    if settings.DEMO_MODE:
        return
    try:
        with SessionLocal() as db:
            backup_service.run_backup(db)
    except Exception:  # a failed backup must never crash the app
        log.exception("Backup failed")


def job_backup_if_missing_today() -> None:
    with SessionLocal() as db:
        gs = get_gym_settings(db)
        last = gs.last_backup_at
    if last is None or last.astimezone(LOCAL_TZ).date() < local_today():
        job_backup()


def job_door_sync() -> None:
    with SessionLocal() as db:
        sync_all(db)


def job_demo_reset() -> None:
    with SessionLocal() as db:
        reset_demo(db)


def run_startup_catchup() -> None:
    """The laptop may have been off at closing time or backup time."""
    job_auto_checkout()
    job_backup_if_missing_today()


def start_scheduler() -> BackgroundScheduler:
    with SessionLocal() as db:
        t = parse_hhmm(get_gym_settings(db).auto_checkout_time)
    sched = BackgroundScheduler(timezone=LOCAL_TZ)
    # Every 15 min too, so a changed auto-checkout time applies without a restart.
    sched.add_job(job_auto_checkout, "cron", hour=t.hour, minute=t.minute, id="auto_checkout")
    sched.add_job(job_auto_checkout, "interval", minutes=15, id="auto_checkout_sweep")
    sched.add_job(job_backup, "cron", hour=22, minute=0, id="backup")
    sched.add_job(job_backup_if_missing_today, "interval", hours=1, id="backup_catchup")
    sched.add_job(job_door_sync, "cron", hour=0, minute=5, id="door_sync")
    if settings.DEMO_MODE:
        sched.add_job(job_demo_reset, "cron", hour=3, minute=0, id="demo_reset")
    sched.start()
    return sched
