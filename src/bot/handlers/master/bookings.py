from __future__ import annotations

import datetime as dt
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import BookingMasterAction, MasterMenu
from src.bot.constants import BookingStatus
from src.bot.db.models.master import Master
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.master import master_main_menu
from src.bot.states.master import BookingNote
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs
from src.bot.utils.time_utils import today_uz

logger = logging.getLogger(__name__)

router = Router()


async def _get_master(session: AsyncSession, telegram_id: int) -> Master | None:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(telegram_id)
    if not user:
        return None
    master_repo = MasterRepository(session)
    return await master_repo.get_by_user_id(user.id)


@router.callback_query(MasterMenu.filter(F.action == "bookings"))
async def bookings_list(callback: CallbackQuery, session: AsyncSession) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    booking_repo = BookingRepository(session)
    today = today_uz()
    bookings = await booking_repo.get_master_bookings(
        master.id, date_from=today, status=None
    )

    if not bookings:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "📅 У вас пока нет предстоящих записей.",
            reply_markup=master_main_menu(),
        )
        await callback.answer()
        return

    buttons: list[list[InlineKeyboardButton]] = []
    for b in bookings[:10]:
        status_icons: dict[str, str] = {
            BookingStatus.CONFIRMED: "✅",
            BookingStatus.PENDING_PAYMENT: "⏳",
            BookingStatus.IN_PROGRESS: "🔄",
            BookingStatus.COMPLETED: "✔️",
        }
        status_icon = status_icons.get(b.status, "❓")

        client_name = b.client.first_name if b.client else "Клиент"
        text = (
            f"{status_icon} {b.booking_date.strftime('%d.%m')} "
            f"{b.start_time.strftime('%H:%M')} — {client_name}"
        )
        buttons.append([
            InlineKeyboardButton(
                text=text,
                callback_data=BookingMasterAction(
                    action="view", booking_id=b.id
                ).pack(),
            )
        ])

    buttons.append([
        InlineKeyboardButton(text="⬅️ Меню", callback_data=MasterMenu(action="main").pack())
    ])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "📅 <b>Ваши записи:</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(BookingMasterAction.filter(F.action == "view"))
async def booking_view(
    callback: CallbackQuery,
    callback_data: BookingMasterAction,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await state.clear()
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    master = await _get_master(session, callback.from_user.id)
    if not master or master.id != booking.master_id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    seq_num = await booking_repo.get_master_booking_number(
        booking.master_id, booking.id,
    )
    client_name = escape_html(booking.client.first_name) if booking.client else "Клиент"
    service_name = escape_html(booking.service.name) if booking.service else "Услуга"
    price_text = format_uzs(booking.price_snapshot) if booking.price_snapshot else "—"
    deposit_text = format_uzs(booking.deposit_snapshot) if booking.deposit_snapshot else "—"

    text = (
        f"📋 <b>Запись #{seq_num}</b>\n\n"
        f"Клиент: {client_name}\n"
        f"Услуга: {service_name}\n"
        f"Дата: {booking.booking_date.strftime('%d.%m.%Y')}\n"
        f"Время: {booking.start_time.strftime('%H:%M')}-{booking.end_time.strftime('%H:%M')}\n"
        f"Цена: {price_text}\n"
        f"Депозит: {deposit_text}\n"
        f"Статус: {booking.status}\n"
    )
    if booking.client_note:
        text += f"\n💬 Заметка клиента: {escape_html(booking.client_note)}"
    if booking.master_note:
        text += f"\n📝 Ваша заметка: {escape_html(booking.master_note)}"

    actions: list[list[InlineKeyboardButton]] = []
    if booking.status == BookingStatus.CONFIRMED:
        actions.append([
            InlineKeyboardButton(
                text="✅ Выполнено",
                callback_data=BookingMasterAction(action="done", booking_id=booking.id).pack(),
            ),
            InlineKeyboardButton(
                text="🚫 Не пришёл",
                callback_data=BookingMasterAction(action="no_show", booking_id=booking.id).pack(),
            ),
        ])
        actions.append([
            InlineKeyboardButton(
                text="🔄 Перенести",
                callback_data=BookingMasterAction(
                    action="reschedule", booking_id=booking.id
                ).pack(),
            ),
            InlineKeyboardButton(
                text="❌ Отменить",
                callback_data=BookingMasterAction(action="cancel", booking_id=booking.id).pack(),
            ),
        ])

    note_label = "📝 Изменить заметку" if booking.master_note else "📝 Заметка"
    actions.append([
        InlineKeyboardButton(
            text=note_label,
            callback_data=BookingMasterAction(
                action="note", booking_id=booking.id
            ).pack(),
        ),
    ])

    actions.append([
        InlineKeyboardButton(text="⬅️ Назад", callback_data=MasterMenu(action="bookings").pack())
    ])

    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=InlineKeyboardMarkup(inline_keyboard=actions)
    )
    await callback.answer()


@router.callback_query(BookingMasterAction.filter(F.action == "done"))
async def booking_done(
    callback: CallbackQuery, callback_data: BookingMasterAction, session: AsyncSession
) -> None:
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    master = await _get_master(session, callback.from_user.id)
    if not master or master.id != booking.master_id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    if booking.status not in (BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS):
        await callback.answer("Нельзя завершить запись в текущем статусе", show_alert=True)
        return

    await booking_repo.update(booking, status=BookingStatus.COMPLETED)
    await callback.answer("Запись отмечена как выполненная!", show_alert=True)

    # Refresh view
    await bookings_list(callback, session)


@router.callback_query(BookingMasterAction.filter(F.action == "no_show"))
async def booking_no_show(
    callback: CallbackQuery, callback_data: BookingMasterAction, session: AsyncSession
) -> None:
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    master = await _get_master(session, callback.from_user.id)
    if not master or master.id != booking.master_id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    if booking.status not in (BookingStatus.CONFIRMED, BookingStatus.IN_PROGRESS):
        await callback.answer("Нельзя отметить неявку в текущем статусе", show_alert=True)
        return

    await booking_repo.update(booking, status=BookingStatus.NO_SHOW)
    await callback.answer("Клиент отмечен как не пришедший. Депозит сохранён.", show_alert=True)
    await bookings_list(callback, session)


@router.callback_query(BookingMasterAction.filter(F.action == "cancel"))
async def booking_cancel(
    callback: CallbackQuery, callback_data: BookingMasterAction, session: AsyncSession
) -> None:
    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)  # type: ignore[arg-type]
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    master = await _get_master(session, callback.from_user.id)
    if not master or master.id != booking.master_id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    if booking.status not in (
        BookingStatus.CONFIRMED, BookingStatus.PENDING_PAYMENT, BookingStatus.IN_PROGRESS
    ):
        await callback.answer("Запись уже завершена или отменена", show_alert=True)
        return

    await booking_repo.update(
        booking,
        status=BookingStatus.CANCELLED_BY_MASTER,
        cancelled_at=dt.datetime.now(tz=dt.timezone.utc),
    )

    # Notify client about cancellation
    try:
        if booking.client:
            master_name = escape_html(master.display_name) if master else "Мастер"
            service_name = escape_html(booking.service.name) if booking.service else "Услуга"
            notify_text = (
                f"❌ <b>Запись отменена мастером</b>\n\n"
                f"Мастер: {master_name}\n"
                f"Услуга: {service_name}\n"
                f"Дата: {booking.booking_date.strftime('%d.%m.%Y')}\n"
                f"Время: {booking.start_time.strftime('%H:%M')}–"
                f"{booking.end_time.strftime('%H:%M')}\n"
            )
            if booking.deposit_snapshot:
                notify_text += (
                    f"\n💰 Депозит {format_uzs(booking.deposit_snapshot)} "
                    f"будет возвращён.\n"
                )
            await callback.bot.send_message(  # type: ignore[union-attr]
                chat_id=booking.client.telegram_id,
                text=notify_text,
            )
    except Exception:
        logger.exception("Failed to notify client about cancellation of booking #%s", booking.id)

    # TODO: trigger full refund to client (Phase 5)
    await callback.answer("Запись отменена. Клиент уведомлён.", show_alert=True)
    await bookings_list(callback, session)


# --- Master note ---

@router.callback_query(BookingMasterAction.filter(F.action == "note"))
async def booking_note_start(
    callback: CallbackQuery,
    callback_data: BookingMasterAction,
    state: FSMContext,
) -> None:
    if callback_data.booking_id is None:
        return
    await state.set_state(BookingNote.waiting_for_note)
    await state.update_data(note_booking_id=callback_data.booking_id)
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=BookingMasterAction(
                action="view", booking_id=callback_data.booking_id
            ).pack(),
        )
    ]])
    await callback.message.edit_text(  # type: ignore[union-attr]
        "📝 Введите заметку к записи (до 500 символов).\n\n"
        "Заметка видна только вам.",
        reply_markup=cancel_kb,
    )
    await callback.answer()


@router.message(BookingNote.waiting_for_note)
async def booking_note_input(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.text:
        await message.answer("Пожалуйста, отправьте текстовое сообщение.")
        return

    note = message.text.strip()
    if len(note) > 500:
        await message.answer("Заметка слишком длинная (максимум 500 символов).")
        return

    data = await state.get_data()
    booking_id = data["note_booking_id"]

    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(booking_id)
    if not booking:
        await message.answer("Запись не найдена.")
        await state.clear()
        return

    master = await _get_master(session, message.from_user.id)  # type: ignore[union-attr]
    if not master or master.id != booking.master_id:
        await message.answer("Нет доступа.")
        await state.clear()
        return

    await booking_repo.update(booking, master_note=note)
    await state.clear()
    await message.answer("✅ Заметка сохранена.", reply_markup=master_main_menu())
