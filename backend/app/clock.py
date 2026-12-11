"""Single source of "now". Everything is stored in UTC and shown in IST.

Tests replace the clock (see ``set_clock``) so date-sensitive rules can be checked
at exact boundaries without waiting for real days to pass.
"""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from app.config import settings

LOCAL_TZ = ZoneInfo(settings.TIMEZONE)


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class FixedClock(Clock):
    def __init__(self, at: datetime) -> None:
        self.at = at

    def now(self) -> datetime:
        return self.at


_clock: Clock = Clock()


def set_clock(clock: Clock) -> None:
    global _clock
    _clock = clock


def get_clock() -> Clock:
    return _clock


def now_utc() -> datetime:
    return _clock.now()


def to_local(dt: datetime) -> datetime:
    return dt.astimezone(LOCAL_TZ)


def local_today() -> date:
    return to_local(now_utc()).date()


def local_date_of(dt: datetime) -> date:
    return to_local(dt).date()


def local_to_utc(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=LOCAL_TZ).astimezone(UTC)
