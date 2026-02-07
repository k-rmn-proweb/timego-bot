from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.deps import get_current_admin, get_session
from src.api.schemas.booking import BookingDetail, BookingRead
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.payment import PaymentRead
from src.bot.db.models.booking import Booking

router = APIRouter(prefix="/bookings", tags=["bookings"])


def _format_tiyin(amount: int | None) -> str | None:
    if amount is None:
        return None
    uzs = amount // 100
    return f"{uzs:,} UZS".replace(",", " ")


def _booking_to_read(b: Booking) -> BookingRead:
    return BookingRead(
        id=b.id,
        master_id=b.master_id,
        client_user_id=b.client_user_id,
        service_id=b.service_id,
        booking_date=b.booking_date,
        start_time=b.start_time,
        end_time=b.end_time,
        status=b.status,
        client_note=b.client_note,
        master_note=b.master_note,
        price_snapshot=b.price_snapshot,
        price_formatted=_format_tiyin(b.price_snapshot),
        deposit_snapshot=b.deposit_snapshot,
        cancelled_at=b.cancelled_at,
        cancellation_reason=b.cancellation_reason,
        created_at=b.created_at,
        master_name=b.master.display_name if b.master else None,
        client_name=b.client.first_name if b.client else None,
        service_name=b.service.name if b.service else None,
    )


@router.get("", response_model=PaginatedResponse[BookingRead])
async def list_bookings(
    status: str | None = None,
    master_id: int | None = None,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[BookingRead]:
    stmt = select(Booking).options(
        selectinload(Booking.master),
        selectinload(Booking.client),
        selectinload(Booking.service),
    )
    count_stmt = select(func.count(Booking.id))

    if status:
        stmt = stmt.where(Booking.status == status)
        count_stmt = count_stmt.where(Booking.status == status)
    if master_id:
        stmt = stmt.where(Booking.master_id == master_id)
        count_stmt = count_stmt.where(Booking.master_id == master_id)
    if date_from:
        stmt = stmt.where(Booking.booking_date >= date_from)
        count_stmt = count_stmt.where(Booking.booking_date >= date_from)
    if date_to:
        stmt = stmt.where(Booking.booking_date <= date_to)
        count_stmt = count_stmt.where(Booking.booking_date <= date_to)

    total = (await session.execute(count_stmt)).scalar_one()
    result = await session.execute(
        stmt.order_by(Booking.id.desc()).offset(offset).limit(limit)
    )
    bookings = result.scalars().all()

    return PaginatedResponse(
        items=[_booking_to_read(b) for b in bookings],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{booking_id}", response_model=BookingDetail)
async def get_booking(
    booking_id: int,
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> BookingDetail:
    booking = await session.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    base = _booking_to_read(booking)
    return BookingDetail(
        **base.model_dump(),
        payments=[
            PaymentRead(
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
            for p in booking.payments
        ],
    )
