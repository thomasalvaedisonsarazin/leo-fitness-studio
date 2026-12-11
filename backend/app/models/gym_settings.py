from datetime import datetime

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import TimestampMixin, UTCDateTime


class GymSettings(TimestampMixin, Base):
    """Single-row table (id = 1) of owner-editable settings."""

    __tablename__ = "gym_settings"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    gym_name: Mapped[str] = mapped_column(String(120), default="LEO FITNESS STUDIO")
    soon_days: Mapped[int] = mapped_column(Integer, default=15)
    urgent_days: Mapped[int] = mapped_column(Integer, default=7)
    auto_checkout_time: Mapped[str] = mapped_column(String(5), default="21:00")
    duplicate_window_seconds: Mapped[int] = mapped_column(Integer, default=120)
    popup_seconds: Mapped[int] = mapped_column(Integer, default=4)
    member_code_prefix: Mapped[str] = mapped_column(String(8), default="LEO")
    staff_idle_lock_minutes: Mapped[int] = mapped_column(Integer, default=5)
    clock_confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=None)
    last_backup_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=None)
    last_usb_backup_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=None)
