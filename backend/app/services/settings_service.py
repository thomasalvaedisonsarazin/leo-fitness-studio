from datetime import time

from sqlalchemy.orm import Session

from app.models import GymSettings


def get_gym_settings(db: Session) -> GymSettings:
    gs = db.get(GymSettings, 1)
    if gs is None:
        gs = GymSettings(id=1)
        db.add(gs)
        db.commit()
    return gs


def parse_hhmm(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m))
