from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin


class Member(TimestampMixin, Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_code: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), index=True)
    phone: Mapped[str] = mapped_column(String(20), index=True)
    email: Mapped[str | None] = mapped_column(String(255), default=None)
    gender: Mapped[str | None] = mapped_column(String(10), default=None)
    date_of_birth: Mapped[date | None] = mapped_column(Date, default=None)
    photo_path: Mapped[str | None] = mapped_column(String(255), default=None)
    status: Mapped[str] = mapped_column(String(10), default="active")  # active|frozen|inactive
    biometric_user_id: Mapped[str | None] = mapped_column(String(40), unique=True, default=None)
    notes: Mapped[str | None] = mapped_column(Text, default=None)
    # Cache of the latest Membership.end_date, kept in sync by membership_service.
    current_end_date: Mapped[date | None] = mapped_column(Date, index=True, default=None)

    memberships: Mapped[list["Membership"]] = relationship(
        back_populates="member", order_by="Membership.end_date.desc()"
    )


class Plan(TimestampMixin, Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    duration_days: Mapped[int] = mapped_column(Integer)
    price_inr: Mapped[int | None] = mapped_column(Integer, default=None)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Membership(TimestampMixin, Base):
    __tablename__ = "memberships"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="CASCADE"), index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)  # inclusive
    amount_paid_inr: Mapped[int | None] = mapped_column(Integer, default=None)
    payment_note: Mapped[str | None] = mapped_column(String(200), default=None)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), default=None)

    member: Mapped[Member] = relationship(back_populates="memberships")
    plan: Mapped[Plan] = relationship()
