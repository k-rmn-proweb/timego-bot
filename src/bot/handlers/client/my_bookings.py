from __future__ import annotations

import datetime as dt
import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.client import ClientBookingAction
from src.bot.constants import BookingStatus
from src.bot.db.models.user import User
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.services.notification_service import NotificationService
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs

logger = logging.getLogger(__name__)

router = Router()


async def _get_user(session: AsyncSession, telegram_id: int) -> User | None:
    user_repo = UserRepository(session)
    return await user_repo.get_by_telegram_id(telegram_id)


@router.callback_query(ClientBookingAction.filter(F.action == "list"))
async def my_bookings_list(callback: CallbackQuery, session: AsyncSession) -> None:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if not user:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    booking_repo = BookingRepository(session)
    bookings = await booking_repo.get_client_bookings(user.id, upcoming_only=True)

    if not bookings:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "У вас нет предстоящих записей."
        )
        await callback.answer()
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for b in bookings[:10]:
        master_name = b.master.display_name if b.master else "Мастер"
        service_name = b.service.name if b.service else ""
        text = (
            f"{b.booking_date.strftime('%d.%m')} {b.start_time.strftime('%H:%M')} "
            f"— {master_name} ({service_name})"
        )
        buttons.append([
            InlineKeyboardButton(
                text=text,
                callback_data=ClientBookingAction(action="view", booking_id=b.id).pack(),
            )
        ])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "📅 <b>Ваши записи:</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(ClientBookingAction.filter(F.action == "view"))
async def booking_view(
    callback: CallbackQuery, callback_data: ClientBookingAction, session: AsyncSession
) -> None:
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    user = await _get_user(session, callback.from_user.id)
    if not user or booking.client_user_id != user.id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    master_name = escape_html(booking.master.display_name) if booking.master else "Мастер"
    service_name = escape_html(booking.service.name) if booking.service else "Услуга"
    price_text = format_uzs(booking.price_snapshot) if booking.price_snapshot else "—"

    text = (
        f"📋 <b>Ваша запись</b>\n\n"
        f"Мастер: {master_name}\n"
        f"Услуга: {service_name}\n"
        f"Дата: {booking.booking_date.strftime('%d.%m.%Y')}\n"
        f"Время: {booking.start_time.strftime('%H:%M')}-{booking.end_time.strftime('%H:%M')}\n"
        f"Цена: {price_text}\n"
        f"Статус: {booking.status}\n"
    )

    actions: list[list[InlineKeyboardButton]] = []
    if booking.status in (BookingStatus.CONFIRMED, BookingStatus.PENDING_PAYMENT):
        actions.append([
            InlineKeyboardButton(
                text="❌ Отменить запись",
                callback_data=ClientBookingAction(
                    action="cancel", booking_id=booking.id
                ).pack(),
            )
        ])

    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=InlineKeyboardMarkup(inline_keyboard=actions) if actions else None,
    )
    await callback.answer()


@router.callback_query(ClientBookingAction.filter(F.action == "cancel"))
async def booking_cancel(
    callback: CallbackQuery, callback_data: ClientBookingAction, session: AsyncSession
) -> None:
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    user = await _get_user(session, callback.from_user.id)
    if not user or booking.client_user_id != user.id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    if booking.status not in (BookingStatus.CONFIRMED, BookingStatus.PENDING_PAYMENT):
        await callback.answer("Запись уже нельзя отменить", show_alert=True)
        return

    # Calculate refund based on cancellation rules
    refund_percent = 0
    if booking.service and booking.service.cancellation_rules:
        now = dt.datetime.now(tz=dt.timezone.utc)
        booking_dt = dt.datetime.combine(
            booking.booking_date, booking.start_time, tzinfo=dt.timezone.utc
        )
        hours_until = (booking_dt - now).total_seconds() / 3600

        for rule in sorted(booking.service.cancellation_rules, key=lambda r: r.hours_before):
            if hours_until >= rule.hours_before:
                refund_percent = rule.refund_percent

    refund_text = ""
    if booking.deposit_snapshot and booking.deposit_snapshot > 0:
        refund_amount = booking.deposit_snapshot * refund_percent // 100
        refund_text = f"\nВозврат: {refund_percent}% ({format_uzs(refund_amount)})"
    else:
        refund_text = "\nДепозит не был внесён."

    await booking_repo.update(
        booking,
        status=BookingStatus.CANCELLED_BY_CLIENT,
        cancelled_at=dt.datetime.now(tz=dt.timezone.utc),
    )

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"❌ Запись отменена.{refund_text}\n\n"
        "Мастер будет уведомлён."
    )
    # TODO: process refund (Phase 5 refund service), notify master (Phase 6)
    await callback.answer()


@router.callback_query(ClientBookingAction.filter(F.action == "confirm_reschedule"))
async def client_confirm_reschedule(
    callback: CallbackQuery, callback_data: ClientBookingAction, session: AsyncSession
) -> None:
    """Client confirms the rescheduled booking."""
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    user = await _get_user(session, callback.from_user.id)
    if not user or booking.client_user_id != user.id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        "✅ Отлично! Ждём вас "
        f"{booking.booking_date.strftime('%d.%m.%Y')} "
        f"в {booking.start_time.strftime('%H:%M')}."
    )

    try:
        notifier = NotificationService(callback.bot)  # type: ignore[arg-type]
        await notifier.notify_master_reschedule_confirmed(booking)
    except Exception:
        logger.exception("Failed to notify master about reschedule confirmation")

    await callback.answer()


@router.callback_query(ClientBookingAction.filter(F.action == "cancel_reschedule"))
async def client_cancel_reschedule(
    callback: CallbackQuery, callback_data: ClientBookingAction, session: AsyncSession
) -> None:
    """Client cancels booking after master's reschedule — full refund."""
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    user = await _get_user(session, callback.from_user.id)
    if not user or booking.client_user_id != user.id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    if booking.status != BookingStatus.CONFIRMED:
        await callback.answer("Запись уже изменена", show_alert=True)
        return

    await booking_repo.update(
        booking,
        status=BookingStatus.CANCELLED_BY_CLIENT,
        cancelled_at=dt.datetime.now(tz=dt.timezone.utc),
        cancellation_reason="Отменена клиентом после переноса мастером",
    )

    refund_text = ""
    if booking.deposit_snapshot and booking.deposit_snapshot > 0:
        refund_text = (
            f"\n💰 Депозит {format_uzs(booking.deposit_snapshot)} будет возвращён полностью."
        )

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"❌ Запись отменена.{refund_text}"
    )

    try:
        notifier = NotificationService(callback.bot)  # type: ignore[arg-type]
        await notifier.notify_master_reschedule_cancelled(booking)
    except Exception:
        logger.exception("Failed to notify master about reschedule cancellation")

    # TODO: process full refund (Phase 5)
    await callback.answer()
