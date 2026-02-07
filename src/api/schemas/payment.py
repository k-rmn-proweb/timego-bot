from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PaymentRead(BaseModel):
    id: int
    booking_id: int | None
    subscription_id: int | None
    payer_user_id: int
    amount: int
    amount_formatted: str | None = None
    currency: str
    payment_type: str
    provider: str
    provider_payment_id: str | None
    status: str
    refund_amount: int
    refund_reason: str | None
    refunded_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True
