from __future__ import annotations

from datetime import date, datetime, time

from pydantic import BaseModel

from src.api.schemas.payment import PaymentRead


class BookingRead(BaseModel):
    id: int
    master_id: int
    client_user_id: int
    service_id: int
    booking_date: date
    start_time: time
    end_time: time
    status: str
    client_note: str | None
    master_note: str | None
    price_snapshot: int | None
    price_formatted: str | None = None
    deposit_snapshot: int | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    created_at: datetime

    # Joined names
    master_name: str | None = None
    client_name: str | None = None
    service_name: str | None = None

    class Config:
        from_attributes = True


class BookingDetail(BookingRead):
    payments: list[PaymentRead] = []
