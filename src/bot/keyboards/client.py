from __future__ import annotations
import datetime as dt

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.bot.callbacks.client import BookSlot, PaymentProvider
from src.bot.utils.time_utils import today_uz

WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS_RU = [
    "", "Янв", "Фев", "Мар", "Апр", "Май", "Июн",
    "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек",
]


def services_keyboard(
    services: list[tuple[int, str, str]],
    master_id: int,
) -> InlineKeyboardMarkup:
    """Build service selection keyboard. services: [(id, name, price_display)]"""
    buttons: list[list[InlineKeyboardButton]] = []
    for service_id, name, price_display in services:
        text = f"{name} — {price_display}" if price_display else name
        buttons.append([
            InlineKeyboardButton(
                text=text,
                callback_data=BookSlot(
                    action="service", master_id=master_id, service_id=service_id
                ).pack(),
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def calendar_keyboard(
    master_id: int,
    service_id: int,
    available_dates: set[dt.date],
    days: int = 14,
) -> InlineKeyboardMarkup:
    """Build date selection keyboard for next N days."""
    today = today_uz()
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for i in range(days):
        d = today + dt.timedelta(days=i + 1)
        if d not in available_dates:
            continue
        weekday = WEEKDAYS_RU[d.weekday()]
        day_str = d.strftime("%Y-%m-%d")
        label = f"{d.day} {MONTHS_RU[d.month]} ({weekday})"

        row.append(
            InlineKeyboardButton(
                text=label,
                callback_data=BookSlot(
                    action="date",
                    master_id=master_id,
                    service_id=service_id,
                    date=day_str,
                ).pack(),
            )
        )
        if len(row) == 2:
            buttons.append(row)
            row = []

    if row:
        buttons.append(row)

    # Back button → return to services list
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=BookSlot(
                action="back_to_services", master_id=master_id,
            ).pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def time_slots_keyboard(
    master_id: int,
    service_id: int,
    date_str: str,
    slots: list[dt.time],
) -> InlineKeyboardMarkup:
    """Build time slot selection keyboard."""
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for slot in slots:
        display_str = slot.strftime("%H:%M")
        cb_str = slot.strftime("%H%M")  # No ':' — it's the CallbackData separator
        row.append(
            InlineKeyboardButton(
                text=display_str,
                callback_data=BookSlot(
                    action="time",
                    master_id=master_id,
                    service_id=service_id,
                    date=date_str,
                    time=cb_str,
                ).pack(),
            )
        )
        if len(row) == 4:
            buttons.append(row)
            row = []

    if row:
        buttons.append(row)

    # Back button → return to date selection
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=BookSlot(
                action="back_to_dates", master_id=master_id, service_id=service_id,
            ).pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def payment_provider_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="💳 Click",
                callback_data=PaymentProvider(provider="click", booking_id=booking_id).pack(),
            ),
            InlineKeyboardButton(
                text="💳 Payme",
                callback_data=PaymentProvider(provider="payme", booking_id=booking_id).pack(),
            ),
        ]
    ])
