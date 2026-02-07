from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_admin, get_session
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.subscription import PlanRead, SubscriptionRead
from src.bot.db.models.subscription import Subscription, SubscriptionPlan

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


def _format_tiyin(amount: int) -> str:
    uzs = amount // 100
    return f"{uzs:,} UZS".replace(",", " ")


@router.get("", response_model=PaginatedResponse[SubscriptionRead])
async def list_subscriptions(
    status: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[SubscriptionRead]:
    stmt = select(Subscription)
    count_stmt = select(func.count(Subscription.id))

    if status:
        stmt = stmt.where(Subscription.status == status)
        count_stmt = count_stmt.where(Subscription.status == status)

    total = (await session.execute(count_stmt)).scalar_one()
    result = await session.execute(
        stmt.order_by(Subscription.id.desc()).offset(offset).limit(limit)
    )
    subs = result.scalars().all()

    return PaginatedResponse(
        items=[
            SubscriptionRead(
                id=s.id,
                master_id=s.master_id,
                plan_id=s.plan_id,
                status=s.status,
                billing_period=s.billing_period,
                current_period_start=s.current_period_start,
                current_period_end=s.current_period_end,
                auto_renew=s.auto_renew,
                created_at=s.created_at,
                master_name=s.master.display_name if s.master else None,
                plan_name=s.plan.display_name if s.plan else None,
            )
            for s in subs
        ],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/plans", response_model=list[PlanRead])
async def list_plans(
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> list[PlanRead]:
    result = await session.execute(
        select(SubscriptionPlan).order_by(SubscriptionPlan.price_monthly)
    )
    plans = result.scalars().all()
    return [
        PlanRead(
            id=p.id,
            name=p.name,
            display_name=p.display_name,
            price_monthly=p.price_monthly,
            price_monthly_formatted=_format_tiyin(p.price_monthly),
            price_yearly=p.price_yearly,
            max_services=p.max_services,
            max_bookings_per_month=p.max_bookings_per_month,
            features=p.features,
            is_active=p.is_active,
        )
        for p in plans
    ]
