from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PlanRead(BaseModel):
    id: int
    name: str
    display_name: str
    price_monthly: int
    price_monthly_formatted: str | None = None
    price_yearly: int | None
    max_services: int
    max_bookings_per_month: int
    features: dict[str, bool] | None
    is_active: bool

    class Config:
        from_attributes = True


class SubscriptionRead(BaseModel):
    id: int
    master_id: int
    plan_id: int
    status: str
    billing_period: str
    current_period_start: datetime
    current_period_end: datetime
    auto_renew: bool
    created_at: datetime

    # Joined
    master_name: str | None = None
    plan_name: str | None = None

    class Config:
        from_attributes = True
