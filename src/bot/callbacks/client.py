from __future__ import annotations
from aiogram.filters.callback_data import CallbackData


class BookSlot(CallbackData, prefix="book"):
    action: str  # "service", "date", "time", "note_skip", "confirm"
    master_id: int | None = None
    service_id: int | None = None
    date: str | None = None  # "2025-03-15"
    time: str | None = None  # "14:30"


class PaymentProvider(CallbackData, prefix="pay"):
    provider: str  # "click" or "payme"
    booking_id: int | None = None


class ClientBookingAction(CallbackData, prefix="cb"):
    action: str  # "list", "view", "cancel", "confirm_cancel", "reschedule"
    booking_id: int | None = None
    page: int = 0
