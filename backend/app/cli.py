"""Command-line helpers.

python -m app.cli create-admin --email owner@leo.in --name "Murali" --password ... --pin 1234
python -m app.cli seed-defaults
python -m app.cli reset-password --email owner@leo.in --password ...
python -m app.cli backup
python -m app.cli restore backups/leo-2026-12-11.db
"""

import argparse
import getpass
import shutil
import sys
from pathlib import Path

from sqlalchemy import select

from app.auth.security import hash_secret
from app.database import SessionLocal, engine
from app.models import User
from app.services import backup_service
from app.services.seed import seed_defaults


def _out(msg: str) -> None:
    sys.stdout.write(msg + "\n")


def create_admin(email: str, name: str, password: str | None, pin: str | None) -> None:
    password = password or getpass.getpass("Password (min 8 chars): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters")
    if pin is not None and not (pin.isdigit() and 4 <= len(pin) <= 6):
        raise SystemExit("PIN must be 4 to 6 digits")
    with SessionLocal() as db:
        seed_defaults(db)
        if db.scalar(select(User).where(User.email == email.lower())):
            raise SystemExit(f"User {email} already exists")
        db.add(
            User(
                email=email.lower(),
                full_name=name,
                role="admin",
                hashed_password=hash_secret(password),
                pin_hash=hash_secret(pin) if pin else None,
            )
        )
        db.commit()
    _out(f"Admin {email} created.")


def reset_password(email: str, password: str | None) -> None:
    password = password or getpass.getpass("New password (min 8 chars): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters")
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == email.lower()))
        if u is None:
            raise SystemExit(f"No user {email}")
        u.hashed_password = hash_secret(password)
        db.commit()
    _out("Password updated.")


def restore(file: Path) -> None:
    target = backup_service.sqlite_db_path()
    if target is None or not file.is_file():
        raise SystemExit("Backup file not found (or database is not SQLite)")
    engine.dispose()
    if target.exists():
        safety = target.with_name(target.stem + ".before-restore.db")
        shutil.copy2(target, safety)
        _out(f"Current database saved as {safety}")
    for suffix in ("-wal", "-shm"):
        Path(str(target) + suffix).unlink(missing_ok=True)
    shutil.copy2(file, target)
    _out(f"Restored {file} -> {target}. Restart the app.")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("create-admin")
    a.add_argument("--email", required=True)
    a.add_argument("--name", required=True)
    a.add_argument("--password")
    a.add_argument("--pin")
    sub.add_parser("seed-defaults")
    r = sub.add_parser("reset-password")
    r.add_argument("--email", required=True)
    r.add_argument("--password")
    sub.add_parser("backup")
    rs = sub.add_parser("restore")
    rs.add_argument("file", type=Path)
    args = p.parse_args(argv)

    if args.cmd == "create-admin":
        create_admin(args.email, args.name, args.password, args.pin)
    elif args.cmd == "seed-defaults":
        with SessionLocal() as db:
            seed_defaults(db)
        _out("Default plans and settings ready.")
    elif args.cmd == "reset-password":
        reset_password(args.email, args.password)
    elif args.cmd == "backup":
        with SessionLocal() as db:
            _out(str(backup_service.run_backup(db)))
    elif args.cmd == "restore":
        restore(args.file)


if __name__ == "__main__":
    main()
