from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_admin, get_session
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.payment import PaymentRead
from src.bot.db.models.payment import Payment

router = APIRouter(prefix="/payments", tags=["payments"])


def _format_tiyin(amount: int) -> str:
    uzs = amount // 100
    return f"{uzs:,} UZS".replace(",", " ")


def _payment_to_read(p: Payment) -> PaymentRead:
    return PaymentRead(
        id=p.id,
        booking_id=p.booking_id,
        subscription_id=p.subscription_id,
        payer_user_id=p.payer_user_id,
        amount=p.amount,
        amount_formatted=_format_tiyin(p.amount),
        currency=p.currency,
        payment_type=p.payment_type,
        provider=p.provider,
        provider_payment_id=p.provider_payment_id,
        status=p.status,
        refund_amount=p.refund_amount,
        refund_reason=p.refund_reason,
        refunded_at=p.refunded_at,
        created_at=p.created_at,
    )


@router.get("", response_model=PaginatedResponse[PaymentRead])
async def list_payments(
    status: str | None = None,
    provider: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[PaymentRead]:
    stmt = select(Payment)
    count_stmt = select(func.count(Payment.id))

    if status:
        stmt = stmt.where(Payment.status == status)
        count_stmt = count_stmt.where(Payment.status == status)
    if provider:
        stmt = stmt.where(Payment.provider == provider)
        count_stmt = count_stmt.where(Payment.provider == provider)

    total = (await session.execute(count_stmt)).scalar_one()
    result = await session.execute(
        stmt.order_by(Payment.id.desc()).offset(offset).limit(limit)
    )
    payments = result.scalars().all()

    return PaginatedResponse(
        items=[_payment_to_read(p) for p in payments],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{payment_id}", response_model=PaymentRead)
async def get_payment(
    payment_id: int,
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> PaymentRead:
    payment = await session.get(Payment, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return _payment_to_read(payment)
