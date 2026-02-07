"""Background scheduler for booking reminders."""
from __future__ import annotations

import logging
from typing import Callable

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler  # type: ignore[import-untyped]
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.constants import REMINDER_CHECK_INTERVAL_MINUTES, REMINDER_HOURS
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.services.notification_service import NotificationService
from src.bot.utils.time_utils import now_uz

logger = logging.getLogger(__name__)


async def _process_reminders(
    bot: Bot, session_factory: Callable[[], AsyncSession]
) -> None:
    notifier = NotificationService(bot)

    for hours in REMINDER_HOURS:
        async with session_factory() as session:
            repo = BookingRepository(session)
            now = now_uz().replace(tzinfo=None)
            bookings = await repo.get_pending_reminders(now, hours)

            for booking in bookings:
                try:
                    await notifier.send_reminder(booking, hours)
                    if hours >= 24:
                        booking.reminder_24h_sent = True
                    else:
                        booking.reminder_1h_sent = True
                except Exception:
                    logger.exception(
                        "Failed to send %dh reminder for booking %s",
                        hours,
                        booking.id,
                    )

            await session.commit()


def create_scheduler(
    bot: Bot, session_factory: Callable[[], AsyncSession]
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _process_reminders,
        "interval",
        minutes=REMINDER_CHECK_INTERVAL_MINUTES,
        args=[bot, session_factory],
        id="booking_reminders",
        replace_existing=True,
    )
    return scheduler
