from __future__ import annotations
import datetime as dt

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import logging

from src.bot.callbacks.client import BookSlot
from src.bot.constants import BookingStatus
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.service_repo import ServiceRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.client import (
    calendar_keyboard,
    payment_provider_keyboard,
    services_keyboard,
    time_slots_keyboard,
)
from src.bot.services.slot_calculator import get_available_dates, get_available_slots
from src.bot.states.client import ClientBooking
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs

logger = logging.getLogger(__name__)

router = Router()


# --- Choose service ---

@router.callback_query(BookSlot.filter(F.action == "service"))
async def choose_service(
    callback: CallbackQuery,
    callback_data: BookSlot,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    master_id = callback_data.master_id
    service_id = callback_data.service_id
    if not master_id or not service_id:
        return

    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(service_id)
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    if service.master_id != master_id:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    await state.set_state(ClientBooking.choosing_date)
    await state.update_data(
        master_id=master_id,
        service_id=service_id,
        service_name=service.name,
        duration_minutes=service.duration_minutes,
        price=service.price,
        deposit_amount=service.deposit_amount,
        deposit_percent=service.deposit_percent,
    )

    # Get available dates
    available_dates = await get_available_dates(
        session, master_id, service_id, service.duration_minutes
    )

    if not available_dates:
        try:
            await callback.message.delete()  # type: ignore[union-attr]
        except Exception:
            pass
        await callback.message.answer(  # type: ignore[union-attr]
            f"К сожалению, для услуги <b>{escape_html(service.name)}</b> нет свободных дат "
            f"в ближайшие 14 дней."
        )
        await state.clear()
        await callback.answer()
        return

    try:
        await callback.message.delete()  # type: ignore[union-attr]
    except Exception:
        pass
    await callback.message.answer(  # type: ignore[union-attr]
        f"Услуга: <b>{escape_html(service.name)}</b> ({service.duration_minutes} мин)\n\n"
        "Выберите дату:",
        reply_markup=calendar_keyboard(master_id, service_id, available_dates),
    )
    await callback.answer()


# --- Choose date ---

@router.callback_query(BookSlot.filter(F.action == "date"))
async def choose_date(
    callback: CallbackQuery,
    callback_data: BookSlot,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if not callback_data.date or not callback_data.master_id or not callback_data.service_id:
        return

    target_date = dt.date.fromisoformat(callback_data.date)
    data = await state.get_data()
    duration = data.get("duration_minutes", 60)

    slots = await get_available_slots(
        session, callback_data.master_id, callback_data.service_id,
        target_date, duration,
    )

    if not slots:
        await callback.answer("На эту дату нет свободных слотов", show_alert=True)
        return

    await state.update_data(booking_date=callback_data.date)
    await state.set_state(ClientBooking.choosing_time)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Дата: <b>{target_date.strftime('%d.%m.%Y')}</b>\n\n"
        "Выберите время:",
        reply_markup=time_slots_keyboard(
            callback_data.master_id,
            callback_data.service_id,
            callback_data.date,
            slots,
        ),
    )
    await callback.answer()


# --- Choose time ---

@router.callback_query(BookSlot.filter(F.action == "time"))
async def choose_time(
    callback: CallbackQuery,
    callback_data: BookSlot,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if not callback_data.time or not callback_data.date:
        return

    # callback_data.time is "HHMM" (no colon), convert to "HH:MM" for display/storage
    raw_time = callback_data.time
    display_time = f"{raw_time[:2]}:{raw_time[2:]}" if len(raw_time) == 4 else raw_time

    data = await state.get_data()
    await state.update_data(
        booking_time=display_time,
        booking_date=callback_data.date,
    )
    await state.set_state(ClientBooking.adding_note)

    display_date = dt.date.fromisoformat(callback_data.date).strftime("%d.%m.%Y")
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Услуга: <b>{escape_html(data.get('service_name'))}</b>\n"
        f"Дата: {display_date}\n"
        f"Время: {display_time}\n\n"
        "Хотите добавить заметку для мастера?\n"
        "Введите текст или отправьте /skip"
    )
    await callback.answer()


# --- Note ---

@router.message(ClientBooking.adding_note)
async def add_note(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if not message.text:
        return

    note = None
    if message.text.strip() != "/skip":
        note = message.text.strip()[:500]

    await state.update_data(client_note=note)
    data = await state.get_data()

    # Build confirmation message
    price_text = format_uzs(data["price"]) if data.get("price") else "Не указана"
    deposit_text = "Нет"
    if data.get("deposit_amount"):
        deposit_text = format_uzs(data["deposit_amount"])
    elif data.get("deposit_percent") and data.get("price"):
        dep_amount = data["price"] * data["deposit_percent"] // 100
        deposit_text = format_uzs(dep_amount)

    await state.set_state(ClientBooking.confirming)

    master_repo = MasterRepository(session)
    master = await master_repo.get_by_id(data["master_id"])
    master_name = escape_html(master.display_name) if master else "Мастер"

    confirm_date = dt.date.fromisoformat(data["booking_date"]).strftime("%d.%m.%Y")
    text = (
        f"📋 <b>Подтверждение записи</b>\n\n"
        f"Мастер: {master_name}\n"
        f"Услуга: {escape_html(data.get('service_name'))}\n"
        f"Дата: {confirm_date}\n"
        f"Время: {data.get('booking_time')}\n"
        f"Цена: {price_text}\n"
        f"Депозит: {deposit_text}\n"
    )
    if note:
        text += f"Заметка: {escape_html(note)}\n"

    from src.bot.callbacks.client import BookSlot as BS
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="✅ Подтвердить запись",
            callback_data=BS(action="confirm").pack(),
        )],
        [InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=BS(action="back_to_time").pack(),
        )],
    ])

    await message.answer(text, reply_markup=confirm_kb)


# --- Confirm booking ---

@router.callback_query(BookSlot.filter(F.action == "confirm"))
async def confirm_booking(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    data = await state.get_data()

    master_id = data.get("master_id")
    service_id = data.get("service_id")
    booking_date_str = data.get("booking_date")
    booking_time_str = data.get("booking_time")

    if not all([master_id, service_id, booking_date_str, booking_time_str]):
        await callback.answer("Ошибка: данные записи потеряны", show_alert=True)
        await state.clear()
        return

    booking_date = dt.date.fromisoformat(booking_date_str)  # type: ignore[arg-type]
    start_time = dt.datetime.strptime(booking_time_str, "%H:%M").time()  # type: ignore[arg-type]
    duration = data.get("duration_minutes", 60)
    end_minutes = start_time.hour * 60 + start_time.minute + duration
    end_time = dt.time(hour=(end_minutes // 60) % 24, minute=end_minutes % 60)

    # Check for overlap (concurrency protection)
    booking_repo = BookingRepository(session)
    if await booking_repo.has_overlap(master_id, booking_date, start_time, end_time):  # type: ignore[arg-type]
        await callback.answer(
            "К сожалению, это время уже занято. Выберите другое.",
            show_alert=True,
        )
        await state.clear()
        return

    # Ensure client user exists
    user_repo = UserRepository(session)
    user, _ = await user_repo.get_or_create(
        telegram_id=callback.from_user.id,
        first_name=callback.from_user.first_name,
        last_name=callback.from_user.last_name,
        username=callback.from_user.username,
    )

    # Calculate deposit
    deposit_snapshot = data.get("deposit_amount")
    if not deposit_snapshot and data.get("deposit_percent") and data.get("price"):
        deposit_snapshot = data["price"] * data["deposit_percent"] // 100

    # Determine initial status
    has_deposit = deposit_snapshot and deposit_snapshot > 0
    status = BookingStatus.PENDING_PAYMENT if has_deposit else BookingStatus.CONFIRMED

    try:
        booking = await booking_repo.create_booking(
            master_id=master_id,  # type: ignore[arg-type]
            client_user_id=user.id,
            service_id=service_id,  # type: ignore[arg-type]
            booking_date=booking_date,
            start_time=start_time,
            end_time=end_time,
            price_snapshot=data.get("price"),
            deposit_snapshot=deposit_snapshot,
            client_note=data.get("client_note"),
            status=status,
        )
    except IntegrityError:
        await session.rollback()
        await callback.answer(
            "К сожалению, это время уже занято. Попробуйте другое.",
            show_alert=True,
        )
        await state.clear()
        return

    await state.clear()

    if has_deposit:
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"Запись создана! Для подтверждения оплатите депозит "
            f"({format_uzs(deposit_snapshot)}).\n\n"  # type: ignore[arg-type]
            "Выберите способ оплаты:",
            reply_markup=payment_provider_keyboard(booking.id),
        )
    else:
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"✅ Запись подтверждена!\n\n"
            f"Дата: {booking_date.strftime('%d.%m.%Y')}\n"
            f"Время: {start_time.strftime('%H:%M')}-{end_time.strftime('%H:%M')}\n\n"
            "Мастер получит уведомление о вашей записи."
        )

        # Notify master about new booking
        try:
            master_repo = MasterRepository(session)
            master = await master_repo.get_by_id(master_id)  # type: ignore[arg-type]
            if master and master.user:
                client_name = escape_html(callback.from_user.full_name) or "Клиент"
                notify_text = (
                    f"🔔 <b>Новая запись!</b>\n\n"
                    f"Клиент: {client_name}\n"
                    f"Услуга: {escape_html(data.get('service_name'))}\n"
                    f"Дата: {booking_date.strftime('%d.%m.%Y')}\n"
                    f"Время: {start_time.strftime('%H:%M')}–{end_time.strftime('%H:%M')}\n"
                )
                if data.get("client_note"):
                    notify_text += f"Заметка: {escape_html(data['client_note'])}\n"
                await callback.bot.send_message(  # type: ignore[union-attr]
                    chat_id=master.user.telegram_id,
                    text=notify_text,
                )
        except Exception:
            logger.exception("Failed to notify master about booking #%s", booking.id)

    await callback.answer()


# --- Back to services (from date selection) ---

@router.callback_query(BookSlot.filter(F.action == "back_to_services"))
async def back_to_services(
    callback: CallbackQuery,
    callback_data: BookSlot,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    master_id = callback_data.master_id
    if not master_id:
        return

    await state.clear()

    master_repo = MasterRepository(session)
    master = await master_repo.get_by_id(master_id)
    if not master:
        await callback.answer("Мастер не найден", show_alert=True)
        return

    service_repo = ServiceRepository(session)
    service_list = await service_repo.get_by_master(master_id)

    if not service_list:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "У мастера пока нет доступных услуг."
        )
        await callback.answer()
        return

    services_data = [
        (s.id, s.name, format_uzs(s.price) if s.price else "Цена не указана")
        for s in service_list
    ]
    kb = services_keyboard(services_data, master_id)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"<b>{escape_html(master.display_name)}</b>\n"
        f"{escape_html(master.description) or ''}\n\n"
        "Выберите услугу для записи:",
        reply_markup=kb,
    )
    await callback.answer()


# --- Back to dates (from time selection) ---

@router.callback_query(BookSlot.filter(F.action == "back_to_dates"))
async def back_to_dates(
    callback: CallbackQuery,
    callback_data: BookSlot,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    master_id = callback_data.master_id
    service_id = callback_data.service_id
    if not master_id or not service_id:
        return

    data = await state.get_data()
    duration = data.get("duration_minutes", 60)

    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(service_id)
    service_name = escape_html(service.name) if service else "Услуга"

    available_dates = await get_available_dates(
        session, master_id, service_id, duration
    )

    await state.set_state(ClientBooking.choosing_date)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Услуга: <b>{service_name}</b> ({duration} мин)\n\n"
        "Выберите дату:",
        reply_markup=calendar_keyboard(master_id, service_id, available_dates),
    )
    await callback.answer()


# --- Back to time (from note/confirm step) ---

@router.callback_query(BookSlot.filter(F.action == "back_to_time"))
async def back_to_time(
    callback: CallbackQuery,
    callback_data: BookSlot,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    data = await state.get_data()
    master_id = data.get("master_id")
    service_id = data.get("service_id")
    booking_date_str = data.get("booking_date")
    duration = data.get("duration_minutes", 60)

    if not master_id or not service_id or not booking_date_str:
        await callback.answer("Ошибка: данные потеряны", show_alert=True)
        return

    target_date = dt.date.fromisoformat(booking_date_str)
    slots = await get_available_slots(
        session, master_id, service_id, target_date, duration,
    )

    await state.set_state(ClientBooking.choosing_time)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Дата: <b>{target_date.strftime('%d.%m.%Y')}</b>\n\n"
        "Выберите время:",
        reply_markup=time_slots_keyboard(
            master_id, service_id, booking_date_str, slots,
        ),
    )
    await callback.answer()


# --- Noop handler for greyed-out dates ---

@router.callback_query(F.data == "noop")
async def noop_handler(callback: CallbackQuery) -> None:
    await callback.answer("Этот день недоступен")
