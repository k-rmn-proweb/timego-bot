from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class RoleSelect(CallbackData, prefix="role"):
    role: str  # "master" or "client"


class MasterMenu(CallbackData, prefix="mm"):
    action: str  # "services", "schedule", "bookings", "profile", "subscription"


class OnboardingAction(CallbackData, prefix="onb"):
    action: str  # "skip", "back", "confirm", "edit_slug"


class ServiceAction(CallbackData, prefix="svc"):
    action: str  # "list", "add", "view", "edit", "delete", "toggle"
    service_id: int | None = None


class ScheduleAction(CallbackData, prefix="sch"):
    action: str  # "view", "toggle_day", "set_hours", "breaks", "add_break", "del_break", ...
    day: int | None = None  # 0-6
    break_id: int | None = None


class ExceptionAction(CallbackData, prefix="exc"):
    action: str  # "add", "view", "delete"
    exception_id: int | None = None


class ProfileAction(CallbackData, prefix="prf"):
    action: str  # "edit", "edit_description", "edit_location", "back"


class BookingMasterAction(CallbackData, prefix="bm"):
    action: str  # "view", "done", "no_show", "cancel", "reschedule", "note", "list"
    booking_id: int | None = None
    page: int = 0


class EmergencyCancelAction(CallbackData, prefix="emc"):
    action: str  # "continue", "date", "cancel_all", "confirm"
    date: str | None = None  # YYYY-MM-DD


class ModerationAction(CallbackData, prefix="mod"):
    action: str  # "approve", "reject"
    master_id: int


class RescheduleAction(CallbackData, prefix="rsch"):
    action: str  # "date", "time", "confirm", "back_dates", "cancel"
    booking_id: int | None = None
    date: str | None = None   # YYYY-MM-DD
    time: str | None = None   # HHMM


class MasterStats(CallbackData, prefix="mst"):
    action: str  # "view"
    period: str = "month"  # "week", "month", "all"


class RejectedMasterAction(CallbackData, prefix="rej"):
    action: str  # "retry"
