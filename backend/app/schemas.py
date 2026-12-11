"""Pydantic request/response models."""

from datetime import date, datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Role = Literal["admin", "staff"]
MemberState = Literal["active", "frozen", "inactive"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth / users ----------
class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PinLoginIn(BaseModel):
    pin: str = Field(pattern=r"^\d{4,6}$")


class RefreshIn(BaseModel):
    refresh_token: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    has_pin: bool = False
    last_login_at: datetime | None = None


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Role = "staff"
    pin: str | None = Field(default=None, pattern=r"^\d{4,6}$")


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    pin: str | None = Field(default=None, pattern=r"^\d{4,6}$")


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
    new_pin: str | None = Field(default=None, pattern=r"^\d{4,6}$")


# ---------- plans ----------
class PlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    duration_days: int = Field(gt=0, le=3660)
    price_inr: int | None = Field(default=None, ge=0)
    is_active: bool = True


class PlanOut(ORM):
    id: int
    name: str
    duration_days: int
    price_inr: int | None
    is_active: bool


# ---------- members ----------
class StatusOut(BaseModel):
    status: str
    allowed: bool
    days_left: int | None
    end_date: date | None
    colour: str


class MemberBase(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=5, max_length=20)
    email: EmailStr | None = None
    gender: Literal["male", "female", "other"] | None = None
    date_of_birth: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    biometric_user_id: str | None = Field(default=None, max_length=40)

    @field_validator("email", "biometric_user_id", "notes", mode="before")
    @classmethod
    def blank_to_none(cls, v: object) -> object:
        return None if isinstance(v, str) and not v.strip() else v


class MemberCreate(MemberBase):
    member_code: str | None = Field(default=None, max_length=20)
    plan_id: int | None = None
    start_date: date | None = None
    amount_paid_inr: int | None = Field(default=None, ge=0)
    payment_note: str | None = Field(default=None, max_length=200)


class MemberUpdate(MemberBase):
    member_code: str | None = Field(default=None, max_length=20)
    status: MemberState | None = None


class MemberOut(ORM):
    id: int
    member_code: str
    full_name: str
    phone: str
    email: str | None
    gender: str | None
    date_of_birth: date | None
    status: str
    biometric_user_id: str | None
    notes: str | None
    current_end_date: date | None
    has_photo: bool = False
    membership: StatusOut | None = None
    created_at: datetime


class MembershipOut(ORM):
    id: int
    plan_id: int
    plan_name: str = ""
    start_date: date
    end_date: date
    amount_paid_inr: int | None
    payment_note: str | None
    created_at: datetime


class RenewIn(BaseModel):
    plan_id: int
    start_date: date | None = None
    end_date: date | None = None
    amount_paid_inr: int | None = Field(default=None, ge=0)
    payment_note: str | None = Field(default=None, max_length=200)


class MembershipUpdate(BaseModel):
    start_date: date
    end_date: date
    amount_paid_inr: int | None = Field(default=None, ge=0)
    payment_note: str | None = Field(default=None, max_length=200)


class VisitOut(ORM):
    id: int
    member_id: int
    member_name: str = ""
    member_code: str = ""
    check_in_at: datetime
    check_out_at: datetime | None
    check_in_source: str
    check_out_source: str | None
    status_at_entry: str
    days_left_at_entry: int | None


class MemberDetailOut(MemberOut):
    memberships: list[MembershipOut]
    visits: list[VisitOut]


T = TypeVar("T")


class Page(BaseModel, Generic[T]):  # noqa: UP046 - keep 3.11 compatible
    items: list[T]
    total: int
    page: int
    page_size: int


# ---------- kiosk ----------
class ScanIn(BaseModel):
    member_code: str = Field(min_length=1, max_length=40)


class ScanMember(BaseModel):
    name: str
    code: str
    photo: str | None = None


class ScanOut(BaseModel):
    result: str
    reason: str
    title: str
    message: str
    colour: str
    time: datetime
    member: ScanMember | None = None
    status: str | None = None
    days_left: int | None = None
    end_date: str | None = None


class KioskConfigOut(BaseModel):
    gym_name: str
    popup_seconds: int
    device_name: str
    demo_mode: bool


class KioskDeviceIn(BaseModel):
    name: str = Field(default="Front Desk Laptop", min_length=1, max_length=80)


class KioskDeviceOut(ORM):
    id: int
    name: str
    is_active: bool
    last_seen_at: datetime | None
    created_at: datetime


class KioskDeviceCreated(KioskDeviceOut):
    token: str


# ---------- access devices ----------
class AccessDeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    vendor: str = Field(default="mock", max_length=40)
    model: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=120)
    direction: Literal["in", "out", "both"] = "both"
    is_active: bool = True


class AccessDeviceOut(ORM):
    id: int
    name: str
    vendor: str
    model: str | None
    address: str | None
    direction: str
    is_active: bool
    last_seen_at: datetime | None


# ---------- settings ----------
class SettingsOut(ORM):
    gym_name: str
    soon_days: int
    urgent_days: int
    auto_checkout_time: str
    duplicate_window_seconds: int
    popup_seconds: int
    member_code_prefix: str
    staff_idle_lock_minutes: int
    clock_confirmed_at: datetime | None
    last_backup_at: datetime | None
    last_usb_backup_at: datetime | None


class SettingsIn(BaseModel):
    gym_name: str = Field(min_length=1, max_length=120)
    soon_days: int = Field(ge=1, le=90)
    urgent_days: int = Field(ge=0, le=60)
    auto_checkout_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    duplicate_window_seconds: int = Field(ge=0, le=3600)
    popup_seconds: int = Field(ge=2, le=30)
    member_code_prefix: str = Field(pattern=r"^[A-Z]{1,8}$")
    staff_idle_lock_minutes: int = Field(ge=1, le=120)


# ---------- dashboard ----------
class DueItem(BaseModel):
    member_id: int
    member_code: str
    full_name: str
    phone: str
    end_date: date
    days_left: int


class AttemptOut(BaseModel):
    id: int
    member_code_entered: str
    member_name: str | None
    result: str
    reason: str
    source: str
    created_at: datetime


class DashboardOut(BaseModel):
    now: datetime
    timezone: str
    inside_now: list[VisitOut]
    today_checkins: int
    due_urgent: list[DueItem]
    due_soon: list[DueItem]
    expired_recent: list[DueItem]
    denied_today: list[AttemptOut]
    total_members: int
    live_members: int
    clock_confirmed_at: datetime | None
    clock_warning: str | None
    last_usb_backup_at: datetime | None
    usb_backup_overdue: bool
    demo_mode: bool
