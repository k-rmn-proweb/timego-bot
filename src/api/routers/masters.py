from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_admin, get_session
from src.api.schemas.common import PaginatedResponse
from src.api.schemas.master import MasterDetail, MasterRead, ScheduleTemplateRead
from src.api.schemas.service import CancellationRuleRead, ServiceRead
from src.bot.config import settings
from src.bot.db.models.booking import Booking
from src.bot.db.models.master import Master
from src.bot.db.models.payment import Payment
from src.bot.db.models.schedule import ScheduleTemplate
from src.bot.db.models.service import Service
from src.bot.db.models.subscription import Subscription
from src.bot.keyboards.common import rejected_retry_keyboard
from src.bot.keyboards.master import master_main_menu

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/masters", tags=["masters"])


def _format_tiyin(amount: int | None) -> str | None:
    if amount is None:
        return None
    uzs = amount // 100
    return f"{uzs:,} UZS".replace(",", " ")


def _master_to_read(m: Master) -> MasterRead:
    return MasterRead(
        id=m.id,
        user_id=m.user_id,
        display_name=m.display_name,
        slug=m.slug,
        description=m.description,
        is_active=m.is_active,
        is_approved=m.is_approved,
        is_onboarded=m.is_onboarded,
        location=m.location,
        timezone=m.timezone,
        emergency_cancel_count=m.emergency_cancel_count,
        created_at=m.created_at,
        telegram_id=m.user.telegram_id if m.user else None,
        username=m.user.username if m.user else None,
    )


@router.get("", response_model=PaginatedResponse[MasterRead])
async def list_masters(
    is_active: bool | None = None,
    search: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> PaginatedResponse[MasterRead]:
    stmt = select(Master)
    count_stmt = select(func.count(Master.id))

    if is_active is not None:
        stmt = stmt.where(Master.is_active.is_(is_active))
        count_stmt = count_stmt.where(Master.is_active.is_(is_active))
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(Master.display_name.ilike(pattern))
        count_stmt = count_stmt.where(Master.display_name.ilike(pattern))

    total = (await session.execute(count_stmt)).scalar_one()
    result = await session.execute(
        stmt.order_by(Master.id.desc()).offset(offset).limit(limit)
    )
    masters = result.scalars().all()

    return PaginatedResponse(
        items=[_master_to_read(m) for m in masters],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{master_id}", response_model=MasterDetail)
async def get_master(
    master_id: int,
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> MasterDetail:
    master = await session.get(Master, master_id)
    if not master:
        raise HTTPException(status_code=404, detail="Master not found")

    # Services
    svc_result = await session.execute(
        select(Service)
        .where(Service.master_id == master_id)
        .order_by(Service.sort_order, Service.id)
    )
    services = svc_result.scalars().all()

    # Schedule
    sch_result = await session.execute(
        select(ScheduleTemplate)
        .where(ScheduleTemplate.master_id == master_id)
        .order_by(ScheduleTemplate.day_of_week)
    )
    schedules = sch_result.scalars().all()

    base = _master_to_read(master)
    return MasterDetail(
        **base.model_dump(),
        services=[
            ServiceRead(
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
            for s in services
        ],
        schedule=[
            ScheduleTemplateRead(
                id=sch.id,
                day_of_week=sch.day_of_week,
                start_time=sch.start_time.isoformat(),
                end_time=sch.end_time.isoformat(),
                is_working=sch.is_working,
            )
            for sch in schedules
        ],
    )


@router.patch("/{master_id}/approve")
async def approve_master(
    master_id: int,
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    master = await session.get(Master, master_id)
    if not master:
        raise HTTPException(status_code=404, detail="Master not found")
    master.is_approved = True
    master.is_active = True
    await session.commit()

    # Notify master via Telegram
    if master.user:
        try:
            bot = Bot(
                token=settings.bot_token,
                default=DefaultBotProperties(parse_mode=ParseMode.HTML),
            )
            async with bot:
                await bot.send_message(
                    master.user.telegram_id,
                    f"✅ Ваш профиль одобрен!\n\n"
                    f"Ваша ссылка для клиентов:\n"
                    f"<code>t.me/{settings.bot_username}?start=m_{master.slug}</code>\n\n"
                    f"Отправьте эту ссылку клиентам!",
                    reply_markup=master_main_menu(),
                )
        except Exception:
            logger.exception("Failed to notify master %s about approval", master_id)

    return {"ok": True}


@router.patch("/{master_id}/reject")
async def reject_master(
    master_id: int,
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    master = await session.get(Master, master_id)
    if not master:
        raise HTTPException(status_code=404, detail="Master not found")
    master.is_approved = False
    master.is_active = False
    await session.commit()

    # Notify master via Telegram
    if master.user:
        try:
            bot = Bot(
                token=settings.bot_token,
                default=DefaultBotProperties(parse_mode=ParseMode.HTML),
            )
            async with bot:
                await bot.send_message(
                    master.user.telegram_id,
                    "К сожалению, ваш профиль не прошёл модерацию.\n\n"
                    "Некоторые данные заполнены некорректно "
                    "или не соответствуют правилам сервиса.",
                    reply_markup=rejected_retry_keyboard(),
                )
        except Exception:
            logger.exception("Failed to notify master %s about rejection", master_id)

    return {"ok": True}


@router.delete("/{master_id}")
async def delete_master(
    master_id: int,
    _admin: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    master = await session.get(Master, master_id)
    if not master:
        raise HTTPException(status_code=404, detail="Master not found")

    active_statuses = ("pending_payment", "confirmed", "in_progress")
    active_booking_count = (
        await session.execute(
            select(func.count(Booking.id)).where(
                Booking.master_id == master_id,
                Booking.status.in_(active_statuses),
            )
        )
    ).scalar_one()

    active_sub_count = (
        await session.execute(
            select(func.count(Subscription.id)).where(
                Subscription.master_id == master_id,
                Subscription.status == "active",
            )
        )
    ).scalar_one()

    if active_booking_count > 0 or active_sub_count > 0:
        raise HTTPException(
            status_code=409,
            detail="Невозможно удалить мастера с активными бронированиями или подписками",
        )

    # Delete payments linked to this master's bookings and subscriptions
    await session.execute(
        delete(Payment).where(
            Payment.booking_id.in_(
                select(Booking.id).where(Booking.master_id == master_id)
            )
        )
    )
    await session.execute(
        delete(Payment).where(
            Payment.subscription_id.in_(
                select(Subscription.id).where(Subscription.master_id == master_id)
            )
        )
    )

    # Delete bookings and subscriptions (no CASCADE on FK)
    await session.execute(
        delete(Booking).where(Booking.master_id == master_id)
    )
    await session.execute(
        delete(Subscription).where(Subscription.master_id == master_id)
    )

    # Delete master; services, schedule cascade via DB ondelete=CASCADE
    await session.execute(
        delete(Master).where(Master.id == master_id)
    )
    await session.commit()
    return {"ok": True}
