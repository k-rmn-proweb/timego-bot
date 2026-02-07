from __future__ import annotations

import datetime as dt
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import BookingMasterAction, RescheduleAction
from src.bot.constants import BookingStatus
from src.bot.db.models.master import Master
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.reschedule import (
    client_reschedule_response_kb,
    reschedule_calendar_kb,
    reschedule_confirm_kb,
    reschedule_slots_kb,
)
from src.bot.services.notification_service import NotificationService
from src.bot.services.slot_calculator import get_available_dates, get_available_slots
from src.bot.states.master import MasterReschedule

logger = logging.getLogger(__name__)

router = Router()


async def _get_master(session: AsyncSession, telegram_id: int) -> Master | None:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(telegram_id)
    if not user:
        return None
    master_repo = MasterRepository(session)
    return await master_repo.get_by_user_id(user.id)


@router.callback_query(BookingMasterAction.filter(F.action == "reschedule"))
async def reschedule_start(
    callback: CallbackQuery,
    callback_data: BookingMasterAction,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Start reschedule flow: show date calendar."""
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    if booking.status != BookingStatus.CONFIRMED:
        await callback.answer("Перенести можно только подтверждённую запись", show_alert=True)
        return

    master = await _get_master(session, callback.from_user.id)
    if not master or master.id != booking.master_id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    service = booking.service
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    duration = service.duration_minutes
    available = await get_available_dates(
        session, master.id, service.id, duration,
        exclude_booking_id=booking.id,
    )

    if not available:
        await callback.answer("Нет свободных дат для переноса", show_alert=True)
        return

    await state.set_state(MasterReschedule.choosing_date)
    await state.update_data(
        booking_id=booking.id,
        master_id=master.id,
        service_id=service.id,
        duration=duration,
        old_date=booking.booking_date.strftime("%d.%m.%Y"),
        old_time=booking.start_time.strftime("%H:%M"),
        old_end_time=booking.end_time.strftime("%H:%M"),
    )

    await callback.message.edit_text(  # type: ignore[union-attr]
        "📅 <b>Перенос записи</b>\n\n"
        f"Текущее время: {booking.booking_date.strftime('%d.%m.%Y')} "
        f"{booking.start_time.strftime('%H:%M')}\n\n"
        "Выберите новую дату:",
        reply_markup=reschedule_calendar_kb(booking.id, available),
    )
    await callback.answer()


@router.callback_query(RescheduleAction.filter(F.action == "date"))
async def reschedule_choose_date(
    callback: CallbackQuery,
    callback_data: RescheduleAction,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Date selected — show available time slots."""
    data = await state.get_data()
    booking_id = data.get("booking_id")
    if not booking_id:
        await callback.answer("Сессия истекла, начните заново", show_alert=True)
        return

    date_str = callback_data.date
    if not date_str:
        await callback.answer("Дата не указана", show_alert=True)
        return
    target_date = dt.date.fromisoformat(date_str)

    slots = await get_available_slots(
        session,
        data["master_id"],
        data["service_id"],
        target_date,
        data["duration"],
        exclude_booking_id=booking_id,
    )

    if not slots:
        await callback.answer("Нет свободных слотов на эту дату", show_alert=True)
        return

    await state.set_state(MasterReschedule.choosing_time)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"⏰ <b>Выберите время на {target_date.strftime('%d.%m.%Y')}:</b>",
        reply_markup=reschedule_slots_kb(booking_id, date_str, slots),
    )
    await callback.answer()


@router.callback_query(RescheduleAction.filter(F.action == "time"))
async def reschedule_choose_time(
    callback: CallbackQuery,
    callback_data: RescheduleAction,
    state: FSMContext,
) -> None:
    """Time selected — show confirmation."""
    data = await state.get_data()
    booking_id = data.get("booking_id")
    if not booking_id:
        await callback.answer("Сессия истекла, начните заново", show_alert=True)
        return

    date_str = callback_data.date
    time_str = callback_data.time
    if not date_str or not time_str:
        await callback.answer("Данные не указаны", show_alert=True)
        return
    target_date = dt.date.fromisoformat(date_str)
    start_time = dt.time(hour=int(time_str[:2]), minute=int(time_str[2:]))
    duration = data["duration"]
    end_dt = dt.datetime.combine(target_date, start_time) + dt.timedelta(minutes=duration)
    end_time = end_dt.time()

    old_date = data["old_date"]
    old_time = data["old_time"]

    text = (
        "🔄 <b>Подтвердите перенос</b>\n\n"
        f"Было: {old_date} {old_time}\n"
        f"Будет: {target_date.strftime('%d.%m.%Y')} "
        f"{start_time.strftime('%H:%M')}–{end_time.strftime('%H:%M')}"
    )

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        reply_markup=reschedule_confirm_kb(booking_id, date_str, time_str),
    )
    await callback.answer()


@router.callback_query(RescheduleAction.filter(F.action == "confirm"))
async def reschedule_confirm(
    callback: CallbackQuery,
    callback_data: RescheduleAction,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Confirm reschedule: update booking, notify client."""
    data = await state.get_data()
    booking_id = data.get("booking_id")
    if not booking_id:
        await callback.answer("Сессия истекла, начните заново", show_alert=True)
        return

    date_str = callback_data.date
    time_str = callback_data.time
    if not date_str or not time_str:
        await callback.answer("Данные не указаны", show_alert=True)
        return
    target_date = dt.date.fromisoformat(date_str)
    start_time = dt.time(hour=int(time_str[:2]), minute=int(time_str[2:]))
    duration = data["duration"]
    end_dt = dt.datetime.combine(target_date, start_time) + dt.timedelta(minutes=duration)
    end_time = end_dt.time()

    booking_repo = BookingRepository(session)

    # Double-check overlap
    has_conflict = await booking_repo.has_overlap(
        data["master_id"], target_date, start_time, end_time,
        exclude_booking_id=booking_id,
    )
    if has_conflict:
        await callback.answer("Слот уже занят, выберите другое время", show_alert=True)
        return

    booking = await booking_repo.get_by_id(booking_id)
    if not booking or booking.status != BookingStatus.CONFIRMED:
        await callback.answer("Запись не найдена или уже изменена", show_alert=True)
        await state.clear()
        return

    old_date = data["old_date"]
    old_time = data["old_time"]

    await booking_repo.update(
        booking,
        booking_date=target_date,
        start_time=start_time,
        end_time=end_time,
        reminder_24h_sent=False,
        reminder_1h_sent=False,
    )

    # Notify client
    try:
        notifier = NotificationService(callback.bot)  # type: ignore[arg-type]
        await notifier.notify_client_reschedule(
            booking,
            old_date=old_date,
            old_time=old_time,
            new_date=target_date.strftime("%d.%m.%Y"),
            new_time=f"{start_time.strftime('%H:%M')}–{end_time.strftime('%H:%M')}",
            reply_markup=client_reschedule_response_kb(booking_id),
        )
    except Exception:
        logger.exception("Failed to send reschedule notification for booking #%s", booking_id)

    await state.clear()
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ Запись перенесена на {target_date.strftime('%d.%m.%Y')} "
        f"{start_time.strftime('%H:%M')}–{end_time.strftime('%H:%M')}.\n"
        "Клиент уведомлён."
    )
    await callback.answer()


@router.callback_query(RescheduleAction.filter(F.action == "back_dates"))
async def reschedule_back_dates(
    callback: CallbackQuery,
    callback_data: RescheduleAction,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Go back to date selection."""
    data = await state.get_data()
    booking_id = data.get("booking_id")
    if not booking_id:
        await callback.answer("Сессия истекла, начните заново", show_alert=True)
        return

    available = await get_available_dates(
        session, data["master_id"], data["service_id"], data["duration"],
        exclude_booking_id=booking_id,
    )

    await state.set_state(MasterReschedule.choosing_date)

    await callback.message.edit_text(  # type: ignore[union-attr]
        "📅 <b>Перенос записи</b>\n\n"
        f"Текущее время: {data['old_date']} {data['old_time']}\n\n"
        "Выберите новую дату:",
        reply_markup=reschedule_calendar_kb(booking_id, available),
    )
    await callback.answer()


@router.callback_query(RescheduleAction.filter(F.action == "cancel"))
async def reschedule_cancel(
    callback: CallbackQuery,
    callback_data: RescheduleAction,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    """Cancel reschedule flow, return to booking view."""
    await state.clear()

    booking_id = callback_data.booking_id
    if not booking_id:
        await callback.answer()
        return

    # Re-trigger booking view by simulating callback_data
    from src.bot.handlers.master.bookings import booking_view

    view_data = BookingMasterAction(action="view", booking_id=booking_id)
    # We need to re-create the FSMContext since we just cleared it
    await booking_view(callback, view_data, state, session)
