from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.bot.callbacks.master import OnboardingAction, RejectedMasterAction, RoleSelect


def role_selection_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🧑‍🔧 Я мастер",
                callback_data=RoleSelect(role="master").pack(),
            )
        ],
        [
            InlineKeyboardButton(
                text="📋 Записаться к мастеру",
                callback_data=RoleSelect(role="client").pack(),
            )
        ],
    ])


def skip_button() -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text="Пропустить ➡️",
        callback_data=OnboardingAction(action="skip").pack(),
    )


def back_button() -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text="⬅️ Назад",
        callback_data=OnboardingAction(action="back").pack(),
    )


def confirm_button() -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text="✅ Подтвердить",
        callback_data=OnboardingAction(action="confirm").pack(),
    )


def skip_back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [skip_button(), back_button()],
    ])


def confirm_back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [confirm_button()],
        [back_button()],
    ])


def rejected_retry_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🔄 Попробовать снова",
            callback_data=RejectedMasterAction(action="retry").pack(),
        )],
    ])
