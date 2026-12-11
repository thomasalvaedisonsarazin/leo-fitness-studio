from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.clock import now_utc
from app.database import Base
from app.models.base import UTCDateTime
from app.models.member import Member


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (Index("ix_visits_member_open", "member_id", "check_out_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"))
    check_in_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    check_out_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=None)
    check_in_source: Mapped[str] = mapped_column(String(10), default="kiosk")
    check_out_source: Mapped[str | None] = mapped_column(String(10), default=None)
    status_at_entry: Mapped[str] = mapped_column(String(12))
    days_left_at_entry: Mapped[int | None] = mapped_column(Integer, default=None)

    member: Mapped[Member] = relationship()


class AccessAttempt(Base):
    __tablename__ = "access_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_code_entered: Mapped[str] = mapped_column(String(40))
    member_id: Mapped[int | None] = mapped_column(
        ForeignKey("members.id", ondelete="SET NULL"), default=None
    )
    result: Mapped[str] = mapped_column(String(10))  # check_in|check_out|denied|duplicate
    reason: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(10))
    device_id: Mapped[int | None] = mapped_column(Integer, default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=now_utc, index=True)

    member: Mapped[Member | None] = relationship()
