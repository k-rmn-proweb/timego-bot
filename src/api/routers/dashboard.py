from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_admin, get_session
from src.api.schemas.dashboard import DashboardStats, DashboardTrends, TrendPoint
from src.bot.db.models.booking import Booking
from src.bot.db.models.master import Master
from src.bot.db.models.payment import Payment
from src.bot.db.models.user import User
from src.bot.utils.time_utils import today_uz

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _format_tiyin(amount: int) -> str:
    uzs = amount // 100
    return f"{uzs:,} UZS".replace(",", " ")


@router.get("/stats", response_model=DashboardTrends)
async def get_dashboard_stats(
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> DashboardTrends:
    today = today_uz()
    month_start = today.replace(day=1)

    # Run all count queries
    total_users = (await session.execute(select(func.count(User.id)))).scalar_one()
    total_masters = (await session.execute(select(func.count(Master.id)))).scalar_one()
    active_masters = (
        await session.execute(
            select(func.count(Master.id)).where(Master.is_active.is_(True))
        )
    ).scalar_one()
    total_bookings = (await session.execute(select(func.count(Booking.id)))).scalar_one()

    total_revenue = (
        await session.execute(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == "completed"
            )
        )
    ).scalar_one()

    bookings_today = (
        await session.execute(
            select(func.count(Booking.id)).where(Booking.booking_date == today)
        )
    ).scalar_one()

    bookings_this_month = (
        await session.execute(
            select(func.count(Booking.id)).where(Booking.booking_date >= month_start)
        )
    ).scalar_one()

    stats = DashboardStats(
        total_users=total_users,
        total_masters=total_masters,
        active_masters=active_masters,
        total_bookings=total_bookings,
        total_revenue_tiyin=total_revenue,
        total_revenue_formatted=_format_tiyin(total_revenue),
        bookings_today=bookings_today,
        bookings_this_month=bookings_this_month,
    )

    # Bookings trend for last 30 days
    thirty_days_ago = today - dt.timedelta(days=30)
    trend_result = await session.execute(
        select(
            cast(Booking.booking_date, Date).label("date"),
            func.count(Booking.id).label("count"),
        )
        .where(Booking.booking_date >= thirty_days_ago)
        .group_by(cast(Booking.booking_date, Date))
        .order_by(cast(Booking.booking_date, Date))
    )
    trend_rows = trend_result.all()
    bookings_trend = [
        TrendPoint(date=str(row.date), count=row.count) for row in trend_rows
    ]

    return DashboardTrends(stats=stats, bookings_trend=bookings_trend)
