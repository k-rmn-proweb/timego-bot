from __future__ import annotations

from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_users: int
    total_masters: int
    active_masters: int
    total_bookings: int
    total_revenue_tiyin: int
    total_revenue_formatted: str
    bookings_today: int
    bookings_this_month: int


class TrendPoint(BaseModel):
    date: str
    count: int


class DashboardTrends(BaseModel):
    stats: DashboardStats
    bookings_trend: list[TrendPoint]
