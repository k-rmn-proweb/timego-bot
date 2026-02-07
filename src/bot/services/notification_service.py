"""Notification service for sending messages to users about booking events."""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

from src.bot.config import settings
from src.bot.db.models.booking import Booking
from src.bot.db.models.master import Master
from src.bot.keyboards.admin import moderation_keyboard
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs

logger = logging.getLogger(__name__)


class NotificationService:
    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def notify_admins_new_master(self, master: Master) -> None:
        """Notify admins about a new master awaiting moderation.

        If ADMIN_GROUP_ID is set, sends to the group; otherwise falls back to DMs.
        """
        text = (
            f"🆕 <b>Новый мастер на модерации</b>\n\n"
            f"Имя: {escape_html(master.display_name)}\n"
            f"Slug: {master.slug}\n"
        )
        if master.description:
            text += f"Описание: {escape_html(master.description)}\n"
        if master.location:
            text += f"Локация: {escape_html(master.location)}\n"

        kb = moderation_keyboard(master.id)

        if settings.admin_group_id:
            await self._send_moderation(settings.admin_group_id, master, text, kb)
        else:
            for admin_id in settings.admin_ids:
                await self._send_moderation(admin_id, master, text, kb)

    async def _send_moderation(
        self, chat_id: int, master: Master, text: str, kb: InlineKeyboardMarkup
    ) -> None:
        try:
            if master.avatar_file_id:
                await self.bot.send_photo(
                    chat_id, photo=master.avatar_file_id, caption=text, reply_markup=kb
                )
            else:
                await self.bot.send_message(chat_id, text, reply_markup=kb)
        except Exception:
            logger.exception("Failed to send moderation message to %s", chat_id)

    async def notify_master_new_booking(self, booking: Booking) -> None:
        """Notify master about a new confirmed booking."""
        if not booking.master or not booking.master.user:
            return
        master_tg_id = booking.master.user.telegram_id
        client_name = escape_html(booking.client.first_name) if booking.client else "Клиент"
        service_name = escape_html(booking.service.name) if booking.service else "Услуга"

        text = (
            f"📅 <b>Новая запись!</b>\n\n"
            f"Клиент: {client_name}\n"
            f"Услуга: {service_name}\n"
            f"Дата: {booking.booking_date.strftime('%d.%m.%Y')}\n"
            f"Время: {booking.start_time.strftime('%H:%M')}-"
            f"{booking.end_time.strftime('%H:%M')}"
        )
        if booking.deposit_snapshot:
            text += f"\nДепозит: {format_uzs(booking.deposit_snapshot)}"

        try:
            await self.bot.send_message(master_tg_id, text)
        except Exception:
            logger.exception("Failed to notify master %s", master_tg_id)

    async def notify_client_confirmed(self, booking: Booking) -> None:
        """Notify client that booking is confirmed."""
        if not booking.client:
            return
        client_tg_id = booking.client.telegram_id
        master_name = escape_html(booking.master.display_name) if booking.master else "Мастер"

        text = (
            f"✅ <b>Запись подтверждена!</b>\n\n"
            f"Мастер: {master_name}\n"
            f"Дата: {booking.booking_date.strftime('%d.%m.%Y')}\n"
            f"Время: {booking.start_time.strftime('%H:%M')}-"
            f"{booking.end_time.strftime('%H:%M')}"
        )
        try:
            await self.bot.send_message(client_tg_id, text)
        except Exception:
            logger.exception("Failed to notify client %s", client_tg_id)

    async def notify_cancellation(
        self, booking: Booking, cancelled_by: str, refund_text: str = ""
    ) -> None:
        """Notify both parties about cancellation."""
        client_tg_id = booking.client.telegram_id if booking.client else None
        master_tg_id = (
            booking.master.user.telegram_id
            if booking.master and booking.master.user
            else None
        )

        if cancelled_by == "client" and master_tg_id:
            client_name = escape_html(booking.client.first_name) if booking.client else "Клиент"
            text = (
                f"❌ Клиент <b>{client_name}</b> отменил запись "
                f"на {booking.booking_date.strftime('%d.%m.%Y')} "
                f"{booking.start_time.strftime('%H:%M')}."
            )
            try:
                await self.bot.send_message(master_tg_id, text)
            except Exception:
                logger.exception("Failed to notify master about cancellation")

        elif cancelled_by == "master" and client_tg_id:
            master_name = escape_html(booking.master.display_name) if booking.master else "Мастер"
            text = (
                f"❌ Мастер <b>{master_name}</b> отменил вашу запись "
                f"на {booking.booking_date.strftime('%d.%m.%Y')} "
                f"{booking.start_time.strftime('%H:%M')}.\n"
                f"{refund_text}"
            )
            try:
                await self.bot.send_message(client_tg_id, text)
            except Exception:
                logger.exception("Failed to notify client about cancellation")

    async def notify_client_reschedule(
        self,
        booking: Booking,
        old_date: str,
        old_time: str,
        new_date: str,
        new_time: str,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> None:
        """Notify client that master rescheduled the booking."""
        if not booking.client:
            return
        client_tg_id = booking.client.telegram_id
        master_name = escape_html(booking.master.display_name) if booking.master else "Мастер"
        service_name = escape_html(booking.service.name) if booking.service else "Услуга"

        text = (
            f"🔄 <b>Мастер перенёс запись</b>\n\n"
            f"Мастер: {master_name}\n"
            f"Услуга: {service_name}\n"
            f"Было: {old_date} {old_time}\n"
            f"Стало: {new_date} {new_time}\n"
        )
        try:
            await self.bot.send_message(
                client_tg_id, text, reply_markup=reply_markup,
            )
        except Exception:
            logger.exception("Failed to notify client about reschedule %s", client_tg_id)

    async def notify_master_reschedule_confirmed(self, booking: Booking) -> None:
        """Notify master that client confirmed the rescheduled booking."""
        if not booking.master or not booking.master.user:
            return
        master_tg_id = booking.master.user.telegram_id
        client_name = escape_html(booking.client.first_name) if booking.client else "Клиент"

        text = (
            f"✅ Клиент <b>{client_name}</b> подтвердил перенос записи "
            f"на {booking.booking_date.strftime('%d.%m.%Y')} "
            f"{booking.start_time.strftime('%H:%M')}."
        )
        try:
            await self.bot.send_message(master_tg_id, text)
        except Exception:
            logger.exception("Failed to notify master about reschedule confirm %s", master_tg_id)

    async def notify_master_reschedule_cancelled(self, booking: Booking) -> None:
        """Notify master that client cancelled after reschedule."""
        if not booking.master or not booking.master.user:
            return
        master_tg_id = booking.master.user.telegram_id
        client_name = escape_html(booking.client.first_name) if booking.client else "Клиент"

        text = (
            f"❌ Клиент <b>{client_name}</b> отменил запись после переноса "
            f"({booking.booking_date.strftime('%d.%m.%Y')} "
            f"{booking.start_time.strftime('%H:%M')})."
        )
        try:
            await self.bot.send_message(master_tg_id, text)
        except Exception:
            logger.exception(
                "Failed to notify master about reschedule cancel %s", master_tg_id
            )

    async def send_reminder(self, booking: Booking, hours_before: int) -> None:
        """Send reminder to both parties."""
        date_str = booking.booking_date.strftime("%d.%m.%Y")
        time_str = booking.start_time.strftime("%H:%M")
        service_name = escape_html(booking.service.name) if booking.service else "Услуга"

        if hours_before >= 24:
            when = "завтра"
        else:
            when = f"через {hours_before}ч"

        # Notify client
        if booking.client:
            client_text = (
                f"⏰ <b>Напоминание</b>\n\n"
                f"Ваша запись {when}:\n"
                f"{service_name} — {date_str} {time_str}"
            )
            try:
                await self.bot.send_message(booking.client.telegram_id, client_text)
            except Exception:
                logger.exception("Failed to send client reminder")

        # Notify master
        if booking.master and booking.master.user:
            client_name = escape_html(booking.client.first_name) if booking.client else "Клиент"
            master_text = (
                f"⏰ <b>Напоминание</b>\n\n"
                f"Запись {when}:\n"
                f"{client_name} — {service_name} — {date_str} {time_str}"
            )
            try:
                await self.bot.send_message(booking.master.user.telegram_id, master_text)
            except Exception:
                logger.exception("Failed to send master reminder")
