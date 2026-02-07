from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_admin, get_session
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.service import CancellationRuleRead, ServiceRead
from src.bot.db.models.service import Service

router = APIRouter(prefix="/services", tags=["services"])


def _format_tiyin(amount: int | None) -> str | None:
    if amount is None:
        return None
    uzs = amount // 100
    return f"{uzs:,} UZS".replace(",", " ")


def _service_to_read(s: Service) -> ServiceRead:
    return ServiceRead(
        id=s.id,
        master_id=s.master_id,
        name=s.name,
        description=s.description,
        duration_minutes=s.duration_minutes,
        price=s.price,
        price_formatted=_format_tiyin(s.price),
        deposit_amount=s.deposit_amount,
        deposit_percent=s.deposit_percent,
        is_active=s.is_active,
        sort_order=s.sort_order,
        created_at=s.created_at,
        cancellation_rules=[
            CancellationRuleRead.model_validate(r) for r in s.cancellation_rules
        ],
    )


@router.get("", response_model=PaginatedResponse[ServiceRead])
async def list_services(
    master_id: int | None = None,
    is_active: bool | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[ServiceRead]:
    stmt = select(Service)
    count_stmt = select(func.count(Service.id))

    if master_id is not None:
        stmt = stmt.where(Service.master_id == master_id)
        count_stmt = count_stmt.where(Service.master_id == master_id)
    if is_active is not None:
        stmt = stmt.where(Service.is_active.is_(is_active))
        count_stmt = count_stmt.where(Service.is_active.is_(is_active))

    total = (await session.execute(count_stmt)).scalar_one()
    result = await session.execute(
        stmt.order_by(Service.id.desc()).offset(offset).limit(limit)
    )
    services = result.scalars().all()

    return PaginatedResponse(
        items=[_service_to_read(s) for s in services],
        total=total,
        offset=offset,
        limit=limit,
    )
