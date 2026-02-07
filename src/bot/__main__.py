from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage

from src.bot.config import settings
from src.bot.db.base import async_session
from src.bot.handlers.admin.moderation import router as moderation_router
from src.bot.handlers.client.booking import router as client_booking_router
from src.bot.handlers.client.my_bookings import router as client_my_bookings_router
from src.bot.handlers.client.payment import router as payment_router
from src.bot.handlers.master.bookings import router as master_bookings_router
from src.bot.handlers.master.emergency_cancel import router as emergency_cancel_router
from src.bot.handlers.master.onboarding import router as onboarding_router
from src.bot.handlers.master.profile import router as profile_router
from src.bot.handlers.master.reschedule import router as reschedule_router
from src.bot.handlers.master.schedule import router as schedule_router
from src.bot.handlers.master.services import router as services_router
from src.bot.handlers.master.statistics import router as statistics_router
from src.bot.handlers.master.subscription import router as subscription_router
from src.bot.handlers.start import router as start_router
from src.bot.middlewares.db import DbSessionMiddleware
from src.bot.services.scheduler import create_scheduler
from src.bot.services.subscription_service import seed_plans


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    storage = RedisStorage.from_url(settings.redis_url)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    dp = Dispatcher(storage=storage)

    dp.update.middleware(DbSessionMiddleware(session_factory=async_session))

    # Master handlers
    dp.include_router(onboarding_router)
    dp.include_router(profile_router)
    dp.include_router(services_router)
    dp.include_router(schedule_router)
    dp.include_router(master_bookings_router)
    dp.include_router(reschedule_router)
    dp.include_router(emergency_cancel_router)
    dp.include_router(subscription_router)
    dp.include_router(statistics_router)

    # Admin handlers
    dp.include_router(moderation_router)

    # Client handlers
    dp.include_router(client_booking_router)
    dp.include_router(client_my_bookings_router)
    dp.include_router(payment_router)

    # Start must be last (catch-all /start)
    dp.include_router(start_router)

    # Seed subscription plans if not exist
    async with async_session() as session:
        await seed_plans(session)
        await session.commit()

    # Start reminder scheduler
    scheduler = create_scheduler(bot, async_session)
    scheduler.start()
    logging.info("Reminder scheduler started")

    logging.info("Starting bot...")
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    asyncio.run(main())
