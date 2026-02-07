from __future__ import annotations

import datetime as dt
import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import MasterMenu, MasterStats
from src.bot.constants import BookingStatus
from src.bot.db.models.booking import Booking
from src.bot.db.models.master import Master
from src.bot.db.models.service import Service
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.master import statistics_keyboard
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs
from src.bot.utils.time_utils import today_uz

logger = logging.getLogger(__name__)

router = Router()

_CANCELLED = (BookingStatus.CANCELLED_BY_CLIENT, BookingStatus.CANCELLED_BY_MASTER)

_PERIOD_TITLES = {
    "week": "за неделю",
    "month": "за месяц",
    "all": "за всё время",
}


async def _get_master(session: AsyncSession, telegram_id: int) -> Master | None:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(telegram_id)
    if not user:
        return None
    master_repo = MasterRepository(session)
    return await master_repo.get_by_user_id(user.id)


def _date_filter(period: str) -> dt.date | None:
    """Return the earliest booking_date to include, or None for all time."""
    today = today_uz()
    if period == "week":
        return today - dt.timedelta(days=6)
    if period == "month":
        return today.replace(day=1)
    return None


async def _show_statistics(
    callback: CallbackQuery,
    session: AsyncSession,
    master_id: int,
    period: str,
) -> None:
    date_from = _date_filter(period)

    # --- aggregate counts ---
    total_q = select(func.count(Booking.id)).where(
        Booking.master_id == master_id,
        Booking.status != BookingStatus.EXPIRED,
    )
    completed_q = select(func.count(Booking.id)).where(
        Booking.master_id == master_id,
        Booking.status == BookingStatus.COMPLETED,
    )
    cancelled_q = select(func.count(Booking.id)).where(
        Booking.master_id == master_id,
        Booking.status.in_(_CANCELLED),
    )
    revenue_q = select(func.coalesce(func.sum(Booking.price_snapshot), 0)).where(
        Booking.master_id == master_id,
        Booking.status == BookingStatus.COMPLETED,
    )
    clients_q = select(func.count(distinct(Booking.client_user_id))).where(
        Booking.master_id == master_id,
        Booking.status != BookingStatus.EXPIRED,
    )

    if date_from is not None:
        total_q = total_q.where(Booking.booking_date >= date_from)
        completed_q = completed_q.where(Booking.booking_date >= date_from)
        cancelled_q = cancelled_q.where(Booking.booking_date >= date_from)
        revenue_q = revenue_q.where(Booking.booking_date >= date_from)
        clients_q = clients_q.where(Booking.booking_date >= date_from)

    total = (await session.execute(total_q)).scalar() or 0
    completed = (await session.execute(completed_q)).scalar() or 0
    cancelled = (await session.execute(cancelled_q)).scalar() or 0
    revenue: int = (await session.execute(revenue_q)).scalar() or 0
    unique_clients = (await session.execute(clients_q)).scalar() or 0

    if total == 0:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "📊 У вас пока нет записей для отображения статистики.",
            reply_markup=statistics_keyboard(period),
        )
        return

    avg_check = revenue // completed if completed else 0
    cancel_pct = cancelled / total * 100 if total else 0.0

    title = _PERIOD_TITLES.get(period, "")
    lines = [
        f"📊 Статистика {title}\n",
        "📋 Записи:",
        f"  Всего: {total}",
        f"  Выполнено: {completed}",
        f"  Отменено: {cancelled}\n",
        "💰 Выручка:",
        f"  Сумма: {format_uzs(revenue)}",
        f"  Средний чек: {format_uzs(avg_check)}\n",
        "📈 Показатели:",
        f"  Процент отмен: {cancel_pct:.1f}%",
        f"  Уникальных клиентов: {unique_clients}",
    ]

    # --- top services by bookings ---
    if completed > 0:
        top_bookings_q = (
            select(Service.name, func.count(Booking.id).label("cnt"))
            .join(Service, Service.id == Booking.service_id)
            .where(
                Booking.master_id == master_id,
                Booking.status == BookingStatus.COMPLETED,
            )
            .group_by(Service.name)
            .order_by(func.count(Booking.id).desc())
            .limit(3)
        )
        top_revenue_q = (
            select(Service.name, func.coalesce(func.sum(Booking.price_snapshot), 0).label("rev"))
            .join(Service, Service.id == Booking.service_id)
            .where(
                Booking.master_id == master_id,
                Booking.status == BookingStatus.COMPLETED,
            )
            .group_by(Service.name)
            .order_by(func.sum(Booking.price_snapshot).desc())
            .limit(3)
        )
        if date_from is not None:
            top_bookings_q = top_bookings_q.where(Booking.booking_date >= date_from)
            top_revenue_q = top_revenue_q.where(Booking.booking_date >= date_from)

        top_bookings = (await session.execute(top_bookings_q)).all()
        top_revenue = (await session.execute(top_revenue_q)).all()

        if top_bookings:
            lines.append("\n🏆 Топ услуг по записям:")
            for i, (name, cnt) in enumerate(top_bookings, 1):
                lines.append(f"  {i}. {escape_html(name)} — {cnt}")

        if top_revenue:
            lines.append("\n💎 Топ услуг по выручке:")
            for i, (name, rev) in enumerate(top_revenue, 1):
                lines.append(f"  {i}. {escape_html(name)} — {format_uzs(int(rev))}")

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=statistics_keyboard(period),
    )


@router.callback_query(MasterMenu.filter(F.action == "statistics"))
async def statistics_entry(callback: CallbackQuery, session: AsyncSession) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return
    await _show_statistics(callback, session, master.id, "month")


@router.callback_query(MasterStats.filter(F.action == "view"))
async def statistics_view(
    callback: CallbackQuery,
    callback_data: MasterStats,
    session: AsyncSession,
) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return
    await _show_statistics(callback, session, master.id, callback_data.period)
