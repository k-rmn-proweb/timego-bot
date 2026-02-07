from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.bot.callbacks.master import ModerationAction


def moderation_keyboard(master_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(
                text="✅ Подтвердить",
                callback_data=ModerationAction(action="approve", master_id=master_id).pack(),
            ),
            InlineKeyboardButton(
                text="❌ Отклонить",
                callback_data=ModerationAction(action="reject", master_id=master_id).pack(),
            ),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)
