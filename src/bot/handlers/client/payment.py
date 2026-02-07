from __future__ import annotations
import logging

from aiogram import Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.client import PaymentProvider
from src.bot.constants import BookingStatus
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs

logger = logging.getLogger(__name__)

router = Router()


# --- Provider selection (stub — real payments will be connected later) ---

@router.callback_query(PaymentProvider.filter())
async def select_provider(
    callback: CallbackQuery,
    callback_data: PaymentProvider,
    session: AsyncSession,
) -> None:
    if not callback_data.booking_id:
        await callback.answer("Ошибка", show_alert=True)
        return

    booking_repo = BookingRepository(session)
    booking = await booking_repo.get_by_id(callback_data.booking_id)
    if not booking or booking.status != BookingStatus.PENDING_PAYMENT:
        await callback.answer("Запись не найдена или уже оплачена", show_alert=True)
        return

    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if not user or booking.client_user_id != user.id:
        await callback.answer("Нет доступа", show_alert=True)
        return

    provider_label = "Click" if callback_data.provider == "click" else "Payme"

    # For now: just confirm the booking and save the chosen provider
    await booking_repo.update(booking, status=BookingStatus.CONFIRMED)

    date_str = booking.booking_date.strftime("%d.%m.%Y")
    time_str = booking.start_time.strftime("%H:%M")
    end_str = booking.end_time.strftime("%H:%M")
    deposit_text = format_uzs(booking.deposit_snapshot) if booking.deposit_snapshot else ""

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ <b>Запись подтверждена!</b>\n\n"
        f"Дата: {date_str}\n"
        f"Время: {time_str}–{end_str}\n"
        f"Способ оплаты: {provider_label}\n"
        + (f"Депозит к оплате: {deposit_text}\n\n" if deposit_text else "\n")
        + "💡 Оплата депозита будет подключена в ближайшее время.\n"
        "Мастер получит уведомление о вашей записи."
    )
    await callback.answer()

    # Notify master about new confirmed booking
    try:
        master_repo = MasterRepository(session)
        master = await master_repo.get_by_id(booking.master_id)
        if master and master.user:
            client_name = escape_html(callback.from_user.full_name) or "Клиент"
            notify_text = (
                f"🔔 <b>Новая запись!</b>\n\n"
                f"Клиент: {client_name}\n"
                f"Дата: {date_str}\n"
                f"Время: {time_str}–{end_str}\n"
                f"Способ оплаты: {provider_label}\n"
            )
            if deposit_text:
                notify_text += f"Депозит: {deposit_text}\n"
            await callback.bot.send_message(  # type: ignore[union-attr]
                chat_id=master.user.telegram_id,
                text=notify_text,
            )
    except Exception:
        logger.exception("Failed to notify master about booking #%s", booking.id)
    # TODO: real Telegram Payments integration
