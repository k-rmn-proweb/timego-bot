from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CancellationRuleRead(BaseModel):
    id: int
    hours_before: int
    refund_percent: int

    class Config:
        from_attributes = True


class ServiceRead(BaseModel):
    id: int
    master_id: int
    name: str
    description: str | None
    duration_minutes: int
    price: int | None
    price_formatted: str | None = None
    deposit_amount: int | None
    deposit_percent: int | None
    is_active: bool
    sort_order: int
    created_at: datetime
    cancellation_rules: list[CancellationRuleRead] = []

    class Config:
        from_attributes = True
