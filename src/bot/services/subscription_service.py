"""Subscription service for managing master subscription plans and limits."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.constants import FREE_MAX_BOOKINGS_PER_MONTH, FREE_MAX_SERVICES, UNLIMITED
from src.bot.db.models.subscription import Subscription, SubscriptionPlan
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.service_repo import ServiceRepository


async def get_active_plan(
    session: AsyncSession, master_id: int
) -> SubscriptionPlan | None:
    """Get the active subscription plan for a master. Returns None if on free tier."""
    result = await session.execute(
        select(Subscription)
        .where(Subscription.master_id == master_id, Subscription.status == "active")
        .order_by(Subscription.current_period_end.desc())
    )
    sub = result.scalar_one_or_none()
    if sub:
        return sub.plan
    return None


async def get_plan_limits(
    session: AsyncSession, master_id: int
) -> tuple[int, int]:
    """Returns (max_services, max_bookings_per_month) for master's plan."""
    plan = await get_active_plan(session, master_id)
    if plan:
        return plan.max_services, plan.max_bookings_per_month
    return FREE_MAX_SERVICES, FREE_MAX_BOOKINGS_PER_MONTH


async def check_service_limit(session: AsyncSession, master_id: int) -> tuple[bool, int, int]:
    """Check if master can create more services. Returns (allowed, current, max)."""
    max_services, _ = await get_plan_limits(session, master_id)
    if max_services == UNLIMITED:
        return True, 0, UNLIMITED

    service_repo = ServiceRepository(session)
    current = await service_repo.count_by_master(master_id)
    return current < max_services, current, max_services


async def check_booking_limit(session: AsyncSession, master_id: int) -> tuple[bool, int, int]:
    """Check if master can accept more bookings this month. Returns (allowed, current, max)."""
    _, max_bookings = await get_plan_limits(session, master_id)
    if max_bookings == UNLIMITED:
        return True, 0, UNLIMITED

    booking_repo = BookingRepository(session)
    current = await booking_repo.count_monthly(master_id)
    return current < max_bookings, current, max_bookings


async def seed_plans(session: AsyncSession) -> None:
    """Seed default subscription plans if they don't exist."""
    result = await session.execute(select(SubscriptionPlan))
    if result.scalars().first():
        return  # Plans already exist

    plans = [
        SubscriptionPlan(
            name="free",
            display_name="Free",
            price_monthly=0,
            max_services=3,
            max_bookings_per_month=20,
            features={"deposits": False, "reminders": True},
        ),
        SubscriptionPlan(
            name="pro",
            display_name="Pro",
            price_monthly=49_000_00,  # 49,000 UZS in tiyin
            price_yearly=490_000_00,
            max_services=10,
            max_bookings_per_month=100,
            features={"deposits": True, "reminders": True, "priority_support": False},
        ),
        SubscriptionPlan(
            name="business",
            display_name="Business",
            price_monthly=99_000_00,  # 99,000 UZS in tiyin
            price_yearly=990_000_00,
            max_services=-1,  # unlimited
            max_bookings_per_month=-1,  # unlimited
            features={
                "deposits": True,
                "reminders": True,
                "priority_support": True,
                "advanced_cancellation": True,
            },
        ),
    ]

    for plan in plans:
        session.add(plan)
    await session.flush()
