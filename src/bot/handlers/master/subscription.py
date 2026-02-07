from __future__ import annotations
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import MasterMenu
from src.bot.db.models.subscription import SubscriptionPlan
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.master import master_main_menu
from src.bot.services.subscription_service import get_active_plan, get_plan_limits
from src.bot.utils.money import format_uzs

router = Router()


@router.callback_query(MasterMenu.filter(F.action == "subscription"))
async def subscription_view(callback: CallbackQuery, session: AsyncSession) -> None:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if not user:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    master_repo = MasterRepository(session)
    master = await master_repo.get_by_user_id(user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    current_plan = await get_active_plan(session, master.id)
    plan_name = current_plan.display_name if current_plan else "Free"
    max_services, max_bookings = await get_plan_limits(session, master.id)

    ms = "безлимит" if max_services == -1 else str(max_services)
    mb = "безлимит" if max_bookings == -1 else str(max_bookings)

    # Get all plans for comparison
    result = await session.execute(
        select(SubscriptionPlan).where(SubscriptionPlan.is_active.is_(True))
    )
    plans = list(result.scalars().all())

    comparison = ""
    for p in plans:
        ps = "∞" if p.max_services == -1 else str(p.max_services)
        pb = "∞" if p.max_bookings_per_month == -1 else str(p.max_bookings_per_month)
        price = "Бесплатно" if p.price_monthly == 0 else f"{format_uzs(p.price_monthly)}/мес"
        marker = " ← текущий" if p.name == (current_plan.name if current_plan else "free") else ""
        comparison += f"<b>{p.display_name}</b>: {price} | {ps} услуг | {pb} записей/мес{marker}\n"

    text = (
        f"⭐ <b>Подписка</b>\n\n"
        f"Текущий план: <b>{plan_name}</b>\n"
        f"Услуг: до {ms}\n"
        f"Записей/мес: до {mb}\n\n"
        f"<b>Все планы:</b>\n{comparison}"
    )

    # TODO: add upgrade buttons with payment (Phase 7 full)
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=master_main_menu()
    )
    await callback.answer()
