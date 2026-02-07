from __future__ import annotations

import datetime as dt
import logging
from collections import defaultdict

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import EmergencyCancelAction, MasterMenu
from src.bot.constants import BookingStatus
from src.bot.db.models.master import Master
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs
from src.bot.utils.time_utils import today_uz

logger = logging.getLogger(__name__)

router = Router()

MONTHS_RU_FULL = [
    "", "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]


def _format_date_ru(d: dt.date) -> str:
    return f"{d.day} {MONTHS_RU_FULL[d.month]}"


async def _get_master(session: AsyncSession, telegram_id: int) -> Master | None:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(telegram_id)
    if not user:
        return None
    master_repo = MasterRepository(session)
    return await master_repo.get_by_user_id(user.id)


def _plural_bookings(n: int) -> str:
    if 11 <= n % 100 <= 19:
        return f"{n} записей"
    last = n % 10
    if last == 1:
        return f"{n} запись"
    if 2 <= last <= 4:
        return f"{n} записи"
    return f"{n} записей"


@router.callback_query(MasterMenu.filter(F.action == "emergency_cancel"))
async def emergency_info(callback: CallbackQuery, session: AsyncSession) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    text = (
        "🚨 <b>Экстренная отмена записей</b>\n\n"
        "Используй, если:\n"
        "• ты заболел\n"
        "• случилась авария\n"
        "• форс-мажор\n\n"
        "Все клиенты получат уведомление,\n"
        "депозиты будут возвращены автоматически."
    )
    buttons = [
        [InlineKeyboardButton(
            text="➡️ Продолжить",
            callback_data=EmergencyCancelAction(action="continue").pack(),
        )],
        [InlineKeyboardButton(
            text="↩️ Назад",
            callback_data=MasterMenu(action="main").pack(),
        )],
    ]
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(EmergencyCancelAction.filter(F.action == "continue"))
async def emergency_choose_date(callback: CallbackQuery, session: AsyncSession) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    booking_repo = BookingRepository(session)
    today = today_uz()
    bookings = await booking_repo.get_master_bookings(master.id, date_from=today)

    active_statuses = {
        BookingStatus.CONFIRMED,
        BookingStatus.IN_PROGRESS,
        BookingStatus.PENDING_PAYMENT,
    }
    active_bookings = [b for b in bookings if b.status in active_statuses]

    if not active_bookings:
        no_bookings_buttons = [[InlineKeyboardButton(
            text="↩️ Назад",
            callback_data=MasterMenu(action="emergency_cancel").pack(),
        )]]
        await callback.message.edit_text(  # type: ignore[union-attr]
            "📅 Нет предстоящих записей.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=no_bookings_buttons),
        )
        await callback.answer()
        return

    by_date: dict[dt.date, int] = defaultdict(int)
    for b in active_bookings:
        by_date[b.booking_date] += 1

    buttons: list[list[InlineKeyboardButton]] = []
    for d in sorted(by_date):
        label = f"{_format_date_ru(d)} — {_plural_bookings(by_date[d])}"
        buttons.append([InlineKeyboardButton(
            text=label,
            callback_data=EmergencyCancelAction(
                action="date", date=d.isoformat(),
            ).pack(),
        )])

    buttons.append([InlineKeyboardButton(
        text="↩️ Назад",
        callback_data=MasterMenu(action="emergency_cancel").pack(),
    )])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "📅 <b>Выбери дату для отмены:</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(EmergencyCancelAction.filter(F.action == "date"))
async def emergency_preview(
    callback: CallbackQuery, callback_data: EmergencyCancelAction, session: AsyncSession,
) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    target_date = dt.date.fromisoformat(callback_data.date)  # type: ignore[arg-type]

    booking_repo = BookingRepository(session)
    bookings = await booking_repo.get_active_for_date(master.id, target_date)

    if not bookings:
        await callback.answer("Нет активных записей на эту дату", show_alert=True)
        return

    bookings.sort(key=lambda b: b.start_time)
    date_str = _format_date_ru(target_date)

    lines = [
        "🚨 <b>Экстренная отмена</b>\n",
        f"📅 {date_str}",
        f"Записей: {len(bookings)}\n",
    ]
    for b in bookings:
        client_name = escape_html(b.client.first_name) if b.client else "Клиент"
        lines.append(f"{b.start_time.strftime('%H:%M')} – {client_name}")

    lines.append("\nВсем клиентам депозит будет возвращён автоматически")

    buttons = [
        [InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=EmergencyCancelAction(action="continue").pack(),
        )],
        [InlineKeyboardButton(
            text="🚨 Отменить все записи",
            callback_data=EmergencyCancelAction(
                action="cancel_all", date=callback_data.date,
            ).pack(),
        )],
    ]
    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(EmergencyCancelAction.filter(F.action == "cancel_all"))
async def emergency_confirm(
    callback: CallbackQuery, callback_data: EmergencyCancelAction, session: AsyncSession,
) -> None:
    target_date = dt.date.fromisoformat(callback_data.date)  # type: ignore[arg-type]
    date_str = _format_date_ru(target_date)

    text = f"Ты точно хочешь отменить <b>ВСЕ</b> записи на {date_str}?"
    buttons = [
        [InlineKeyboardButton(
            text="↩️ Назад",
            callback_data=EmergencyCancelAction(
                action="date", date=callback_data.date,
            ).pack(),
        )],
        [InlineKeyboardButton(
            text="🚨 Да, отменить все",
            callback_data=EmergencyCancelAction(
                action="confirm", date=callback_data.date,
            ).pack(),
        )],
    ]
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await callback.answer()


@router.callback_query(EmergencyCancelAction.filter(F.action == "confirm"))
async def emergency_execute(
    callback: CallbackQuery, callback_data: EmergencyCancelAction, session: AsyncSession,
) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    target_date = dt.date.fromisoformat(callback_data.date)  # type: ignore[arg-type]

    await callback.message.edit_text("⏳ Отменяю записи...")  # type: ignore[union-attr]

    booking_repo = BookingRepository(session)
    bookings = await booking_repo.get_active_for_date(master.id, target_date)

    now = dt.datetime.now(tz=dt.timezone.utc)
    cancelled_count = 0
    master_name = escape_html(master.display_name) if master else "Мастер"

    for booking in bookings:
        await booking_repo.update(
            booking,
            status=BookingStatus.CANCELLED_BY_MASTER,
            cancelled_at=now,
        )
        cancelled_count += 1

        # Notify client
        try:
            if booking.client:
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
            logger.exception(
                "Failed to notify client about emergency cancellation of booking #%s",
                booking.id,
            )

    # Increment emergency cancel counter
    master_repo = MasterRepository(session)
    await master_repo.update(
        master, emergency_cancel_count=master.emergency_cancel_count + 1,
    )

    text = (
        f"✅ {_plural_bookings(cancelled_count)} отменено\n"
        f"💸 Все депозиты возвращены клиентам"
    )
    buttons = [[InlineKeyboardButton(
        text="⬅️ Меню",
        callback_data=MasterMenu(action="main").pack(),
    )]]
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
