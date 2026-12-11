"""All member-facing wording in one place so the kiosk, door and admin UI agree."""

from datetime import date

from app.services.membership_status import Status, StatusResult


def fmt_date(d: date) -> str:
    return d.strftime("%d %b %Y")


def first_name(full_name: str) -> str:
    return full_name.strip().split(" ")[0] if full_name.strip() else full_name


def check_in_message(name: str, res: StatusResult) -> tuple[str, str]:
    title = f"Welcome back, {first_name(name)}!"
    d = res.days_left
    end = fmt_date(res.end_date) if res.end_date else ""
    if res.status == Status.DUE_URGENT and d is not None:
        if d == 0:
            return title, "Your membership ends TODAY. Please renew at the front desk."
        day_word = "day" if d == 1 else "days"
        return title, f"Only {d} {day_word} left! Your membership ends on {end}. Renew soon."
    if res.status == Status.DUE_SOON:
        return title, (
            f"Gentle reminder: your membership ends on {end} ({d} days left). "
            "Please renew at the front desk."
        )
    return title, "Have a great workout!"


def denied_message(name: str | None, res: StatusResult | None) -> tuple[str, str]:
    if res is None or name is None:
        return "Member ID not found", "Please check your ID and try again, or ask the front desk."
    who = first_name(name)
    if res.status == Status.EXPIRED and res.end_date:
        return (
            f"Sorry {who}, your subscription has ended",
            f"It ended on {fmt_date(res.end_date)}. Please renew at the front desk to continue.",
        )
    if res.status == Status.FROZEN:
        return f"{who}, your membership is on hold", "Please see the front desk."
    if res.status == Status.NO_PLAN:
        return f"{who}, no active plan found", "Please see the front desk to start a plan."
    return f"Sorry {who}, access not allowed", "Please see the front desk."


def check_out_message(name: str, minutes: int) -> tuple[str, str]:
    h, m = divmod(max(minutes, 0), 60)
    spent = f"{h}h {m}m" if h else f"{m} min"
    return f"Goodbye {first_name(name)}!", f"You trained for {spent}. See you next time!"
