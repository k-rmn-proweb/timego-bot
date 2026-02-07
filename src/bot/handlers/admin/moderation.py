from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import ModerationAction
from src.bot.config import settings
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.utils.html import escape_html
from src.bot.keyboards.common import rejected_retry_keyboard
from src.bot.keyboards.master import master_main_menu

logger = logging.getLogger(__name__)

router = Router()


@router.callback_query(ModerationAction.filter(F.action == "approve"))
async def approve_master(
    callback: CallbackQuery, callback_data: ModerationAction, session: AsyncSession
) -> None:
    master_repo = MasterRepository(session)
    master = await master_repo.get_by_id(callback_data.master_id)
    if not master:
        await callback.answer("Мастер не найден", show_alert=True)
        return

    master.is_approved = True
    await session.flush()

    # Notify master
    if master.user:
        try:
            await callback.bot.send_message(  # type: ignore[union-attr]
                master.user.telegram_id,
                f"✅ Ваш профиль одобрен!\n\n"
                f"Ваша ссылка для клиентов:\n"
                f"<code>t.me/{settings.bot_username}?start=m_{master.slug}</code>\n\n"
                f"Отправьте эту ссылку клиентам!",
                reply_markup=master_main_menu(),
            )
        except Exception:
            logger.exception("Failed to notify master %s about approval", master.id)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"✅ Мастер <b>{escape_html(master.display_name)}</b> одобрен.",
    )
    await callback.answer()


@router.callback_query(ModerationAction.filter(F.action == "reject"))
async def reject_master(
    callback: CallbackQuery, callback_data: ModerationAction, session: AsyncSession
) -> None:
    master_repo = MasterRepository(session)
    master = await master_repo.get_by_id(callback_data.master_id)
    if not master:
        await callback.answer("Мастер не найден", show_alert=True)
        return

    master.is_approved = False
    master.is_active = False
    await session.flush()

    # Notify master
    if master.user:
        try:
            await callback.bot.send_message(  # type: ignore[union-attr]
                master.user.telegram_id,
                "К сожалению, ваш профиль не прошёл модерацию.\n\n"
                "Некоторые данные заполнены некорректно "
                "или не соответствуют правилам сервиса.",
                reply_markup=rejected_retry_keyboard(),
            )
        except Exception:
            logger.exception("Failed to notify master %s about rejection", master.id)

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"❌ Мастер <b>{escape_html(master.display_name)}</b> отклонён.",
    )
    await callback.answer()
