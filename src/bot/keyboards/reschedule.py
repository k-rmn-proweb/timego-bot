from __future__ import annotations

import datetime as dt

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.bot.callbacks.client import ClientBookingAction
from src.bot.callbacks.master import RescheduleAction
from src.bot.utils.time_utils import today_uz

WEEKDAYS_RU = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
MONTHS_RU = [
    "", "Янв", "Фев", "Мар", "Апр", "Май", "Июн",
    "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек",
]


def reschedule_calendar_kb(
    booking_id: int,
    available_dates: set[dt.date],
    days: int = 14,
) -> InlineKeyboardMarkup:
    """Calendar keyboard for reschedule date selection."""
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
                callback_data=RescheduleAction(
                    action="date", booking_id=booking_id, date=day_str,
                ).pack(),
            )
        )
        if len(row) == 2:
            buttons.append(row)
            row = []

    if row:
        buttons.append(row)

    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=RescheduleAction(
                action="cancel", booking_id=booking_id,
            ).pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def reschedule_slots_kb(
    booking_id: int,
    date_str: str,
    slots: list[dt.time],
) -> InlineKeyboardMarkup:
    """Time slot keyboard for reschedule."""
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for slot in slots:
        display_str = slot.strftime("%H:%M")
        cb_str = slot.strftime("%H%M")
        row.append(
            InlineKeyboardButton(
                text=display_str,
                callback_data=RescheduleAction(
                    action="time", booking_id=booking_id,
                    date=date_str, time=cb_str,
                ).pack(),
            )
        )
        if len(row) == 4:
            buttons.append(row)
            row = []

    if row:
        buttons.append(row)

    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=RescheduleAction(
                action="back_dates", booking_id=booking_id,
            ).pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def reschedule_confirm_kb(
    booking_id: int,
    date_str: str,
    time_str: str,
) -> InlineKeyboardMarkup:
    """Confirmation keyboard: confirm or go back to slots."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Подтвердить",
                callback_data=RescheduleAction(
                    action="confirm", booking_id=booking_id,
                    date=date_str, time=time_str,
                ).pack(),
            ),
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data=RescheduleAction(
                    action="back_dates", booking_id=booking_id,
                ).pack(),
            ),
        ],
    ])


def client_reschedule_response_kb(booking_id: int) -> InlineKeyboardMarkup:
    """Client response keyboard: OK or cancel after reschedule."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ OK",
                callback_data=ClientBookingAction(
                    action="confirm_reschedule", booking_id=booking_id,
                ).pack(),
            ),
            InlineKeyboardButton(
                text="❌ Отменить запись",
                callback_data=ClientBookingAction(
                    action="cancel_reschedule", booking_id=booking_id,
                ).pack(),
            ),
        ]
    ])
