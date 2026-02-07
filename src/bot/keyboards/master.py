from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from src.bot.callbacks.master import MasterMenu, MasterStats, ProfileAction, ServiceAction


def master_main_menu() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(
            text="📋 Мои услуги",
            callback_data=MasterMenu(action="services").pack(),
        )],
        [InlineKeyboardButton(
            text="🕐 Мой график",
            callback_data=MasterMenu(action="schedule").pack(),
        )],
        [InlineKeyboardButton(
            text="📅 Мои записи",
            callback_data=MasterMenu(action="bookings").pack(),
        )],
        [InlineKeyboardButton(
            text="📊 Статистика",
            callback_data=MasterMenu(action="statistics").pack(),
        )],
        [InlineKeyboardButton(
            text="👤 Мой профиль",
            callback_data=MasterMenu(action="profile").pack(),
        )],
        [InlineKeyboardButton(
            text="⭐ Подписка",
            callback_data=MasterMenu(action="subscription").pack(),
        )],
        [InlineKeyboardButton(
            text="🚨 Экстренная отмена",
            callback_data=MasterMenu(action="emergency_cancel").pack(),
        )],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def profile_view_keyboard(is_active: bool = True) -> InlineKeyboardMarkup:
    toggle_text = "⏸ Деактивировать профиль" if is_active else "▶️ Активировать профиль"
    buttons: list[list[InlineKeyboardButton]] = []
    buttons.append([InlineKeyboardButton(
        text=toggle_text,
        callback_data=ProfileAction(action="toggle_active").pack(),
    )])
    buttons.append([InlineKeyboardButton(
        text="🔗 Поделиться ссылкой",
        callback_data=ProfileAction(action="share_link").pack(),
    )])
    buttons.append([InlineKeyboardButton(
        text="✏️ Редактировать профиль",
        callback_data=ProfileAction(action="edit").pack(),
    )])
    buttons.append([InlineKeyboardButton(
        text="⬅️ Меню",
        callback_data=MasterMenu(action="main").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def profile_edit_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(
            text="📝 Описание",
            callback_data=ProfileAction(action="edit_description").pack(),
        )],
        [InlineKeyboardButton(
            text="📍 Локация",
            callback_data=ProfileAction(action="edit_location").pack(),
        )],
        [InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=ProfileAction(action="back").pack(),
        )],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def services_list_keyboard(
    services: list[tuple[int, str, bool]],
) -> InlineKeyboardMarkup:
    """Build keyboard from list of (service_id, name, is_active)."""
    buttons: list[list[InlineKeyboardButton]] = []
    for service_id, name, is_active in services:
        status = "✅" if is_active else "⏸️"
        buttons.append([
            InlineKeyboardButton(
                text=f"{status} {name}",
                callback_data=ServiceAction(action="view", service_id=service_id).pack(),
            )
        ])
    buttons.append([
        InlineKeyboardButton(
            text="➕ Добавить услугу",
            callback_data=ServiceAction(action="add").pack(),
        )
    ])
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Меню",
            callback_data=MasterMenu(action="main").pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def service_view_keyboard(service_id: int, is_active: bool) -> InlineKeyboardMarkup:
    """Keyboard for viewing a single service: edit, toggle, delete, back."""
    toggle_text = "⏸ Деактивировать" if is_active else "▶️ Активировать"
    buttons = [
        [InlineKeyboardButton(
            text="✏️ Редактировать",
            callback_data=ServiceAction(action="edit", service_id=service_id).pack(),
        )],
        [InlineKeyboardButton(
            text=toggle_text,
            callback_data=ServiceAction(action="toggle", service_id=service_id).pack(),
        )],
        [InlineKeyboardButton(
            text="🗑 Удалить",
            callback_data=ServiceAction(action="delete", service_id=service_id).pack(),
        )],
        [InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=MasterMenu(action="services").pack(),
        )],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def service_edit_fields_keyboard(service_id: int) -> InlineKeyboardMarkup:
    """Keyboard for choosing which field to edit."""
    buttons = [
        [InlineKeyboardButton(
            text="📝 Название",
            callback_data=ServiceAction(action="edit_name", service_id=service_id).pack(),
        )],
        [InlineKeyboardButton(
            text="⏱ Длительность",
            callback_data=ServiceAction(action="edit_duration", service_id=service_id).pack(),
        )],
        [InlineKeyboardButton(
            text="💰 Цена",
            callback_data=ServiceAction(action="edit_price", service_id=service_id).pack(),
        )],
        [InlineKeyboardButton(
            text="💵 Депозит",
            callback_data=ServiceAction(action="edit_deposit", service_id=service_id).pack(),
        )],
        [InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=ServiceAction(action="view", service_id=service_id).pack(),
        )],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def service_creation_nav(back_action: str | None = None) -> InlineKeyboardMarkup:
    """Navigation keyboard for service creation steps: optional Back + Cancel."""
    row: list[InlineKeyboardButton] = []
    if back_action:
        row.append(InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=ServiceAction(action=back_action).pack(),
        ))
    row.append(InlineKeyboardButton(
        text="❌ Отмена",
        callback_data=ServiceAction(action="cancel_add").pack(),
    ))
    return InlineKeyboardMarkup(inline_keyboard=[row])


# keep old name as alias for imports that already use it
cancel_add_keyboard = service_creation_nav


def duration_keyboard(
    back_action: str | None = None,
    cancel_action: str = "cancel_add",
) -> InlineKeyboardMarkup:
    durations = [15, 30, 45, 60, 90, 120]
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for d in durations:
        if d < 60:
            label = f"{d} мин"
        else:
            h = d // 60
            m = d % 60
            label = f"{h}ч" if m == 0 else f"{h}ч {m}мин"
        row.append(InlineKeyboardButton(text=label, callback_data=f"dur_{d}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(
        text="✏️ Другое", callback_data="dur_custom"
    )])
    nav_row: list[InlineKeyboardButton] = []
    if back_action:
        nav_row.append(InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=ServiceAction(action=back_action).pack(),
        ))
    nav_row.append(InlineKeyboardButton(
        text="❌ Отмена",
        callback_data=ServiceAction(action=cancel_action).pack(),
    ))
    buttons.append(nav_row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


_PERIOD_LABELS = [
    ("week", "📅 Неделя"),
    ("month", "📆 Месяц"),
    ("all", "📊 Всё время"),
]


def statistics_keyboard(current_period: str) -> InlineKeyboardMarkup:
    """Keyboard with period toggle buttons for master statistics."""
    period_row: list[InlineKeyboardButton] = []
    for period, label in _PERIOD_LABELS:
        text = f"✓ {label}" if period == current_period else label
        period_row.append(InlineKeyboardButton(
            text=text,
            callback_data=MasterStats(action="view", period=period).pack(),
        ))
    return InlineKeyboardMarkup(inline_keyboard=[
        period_row,
        [InlineKeyboardButton(
            text="⬅️ Меню",
            callback_data=MasterMenu(action="main").pack(),
        )],
    ])
