from __future__ import annotations

import datetime as dt

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import MasterMenu, ScheduleAction
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.schedule_repo import ScheduleRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.states.master import ScheduleSetup

router = Router()

WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


async def _get_master(session: AsyncSession, telegram_id: int):  # type: ignore[no-untyped-def]
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(telegram_id)
    if not user:
        return None
    master_repo = MasterRepository(session)
    return await master_repo.get_by_user_id(user.id)


def _schedule_overview_keyboard(
    schedule: list[tuple[int, bool, str]],
) -> InlineKeyboardMarkup:
    """Build schedule overview. schedule: [(day_of_week, is_working, hours_str)]"""
    buttons: list[list[InlineKeyboardButton]] = []
    for day, is_working, hours in schedule:
        status = "✅" if is_working else "❌"
        text = f"{status} {WEEKDAYS[day]}: {hours}"
        row = [
            InlineKeyboardButton(
                text=text,
                callback_data=ScheduleAction(action="toggle_day", day=day).pack(),
            ),
            InlineKeyboardButton(
                text="⏰",
                callback_data=ScheduleAction(action="set_hours", day=day).pack(),
            ),
        ]
        if is_working:
            row.append(InlineKeyboardButton(
                text="☕",
                callback_data=ScheduleAction(action="breaks", day=day).pack(),
            ))
        buttons.append(row)
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Меню",
            callback_data=MasterMenu(action="main").pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# --- Cancel schedule editing ---

@router.callback_query(ScheduleAction.filter(F.action == "cancel"))
async def schedule_cancel(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    await state.clear()
    await callback.answer("Отменено")
    await schedule_overview(callback, session)


# --- Schedule overview ---

async def _build_schedule_overview(
    session: AsyncSession, master_id: int
) -> tuple[str, InlineKeyboardMarkup]:
    """Build schedule overview text and keyboard."""
    schedule_repo = ScheduleRepository(session)
    templates = await schedule_repo.get_weekly_schedule(master_id)

    template_map = {t.day_of_week: t for t in templates}
    overview: list[tuple[int, bool, str]] = []
    for day in range(7):
        t = template_map.get(day)
        if t and t.is_working:
            hours = f"{t.start_time.strftime('%H:%M')}-{t.end_time.strftime('%H:%M')}"
            breaks_str = ""
            if t.breaks:
                breaks_str = " (перерыв: " + ", ".join(
                    f"{b.start_time.strftime('%H:%M')}-{b.end_time.strftime('%H:%M')}"
                    for b in t.breaks
                ) + ")"
            overview.append((day, True, hours + breaks_str))
        else:
            overview.append((day, False, "выходной"))

    text = (
        "🕐 <b>Ваш график работы</b>\n\n"
        "Нажмите на день для включения/выключения.\n"
        "⏰ — установка часов, ☕ — перерывы."
    )
    return text, _schedule_overview_keyboard(overview)


@router.callback_query(MasterMenu.filter(F.action == "schedule"))
async def schedule_overview(callback: CallbackQuery, session: AsyncSession) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    text, keyboard = await _build_schedule_overview(session, master.id)
    await callback.message.edit_text(text, reply_markup=keyboard)  # type: ignore[union-attr]
    await callback.answer()


# --- Toggle day ---

@router.callback_query(ScheduleAction.filter(F.action == "toggle_day"))
async def toggle_day(
    callback: CallbackQuery, callback_data: ScheduleAction, session: AsyncSession
) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master or callback_data.day is None:
        await callback.answer("Ошибка", show_alert=True)
        return

    schedule_repo = ScheduleRepository(session)
    template = await schedule_repo.get_day_template(master.id, callback_data.day)

    if template:
        await schedule_repo.toggle_day(master.id, callback_data.day)
    else:
        # Create default working day
        await schedule_repo.upsert_day(
            master.id, callback_data.day,
            start_time=dt.time(9, 0),
            end_time=dt.time(18, 0),
            is_working=True,
        )

    # Refresh overview
    await schedule_overview(callback, session)


# --- Set hours ---

@router.callback_query(ScheduleAction.filter(F.action == "set_hours"))
async def set_hours_start(
    callback: CallbackQuery,
    callback_data: ScheduleAction,
    state: FSMContext,
) -> None:
    if callback_data.day is None:
        return
    await state.set_state(ScheduleSetup.setting_hours)
    await state.update_data(editing_day=callback_data.day)
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=ScheduleAction(action="cancel").pack(),
        )
    ]])
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Установка часов для <b>{WEEKDAYS[callback_data.day]}</b>\n\n"
        "Введите время начала и конца через дефис.\n"
        "Формат: <code>09:00-18:00</code>",
        reply_markup=cancel_kb,
    )
    await callback.answer()


@router.message(ScheduleSetup.setting_hours)
async def set_hours_input(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.text:
        return

    text = message.text.strip()
    parts = text.split("-")
    if len(parts) != 2:
        await message.answer("Формат: <code>09:00-18:00</code>")
        return

    try:
        start = dt.datetime.strptime(parts[0].strip(), "%H:%M").time()
        end = dt.datetime.strptime(parts[1].strip(), "%H:%M").time()
    except ValueError:
        await message.answer("Неверный формат времени. Используйте <code>HH:MM-HH:MM</code>")
        return

    if start == end:
        await message.answer("Время начала и конца не должны совпадать:")
        return

    data = await state.get_data()
    day = data["editing_day"]

    master = await _get_master(session, message.from_user.id)  # type: ignore[union-attr]
    if not master:
        await message.answer("Ошибка: мастер не найден")
        await state.clear()
        return

    schedule_repo = ScheduleRepository(session)
    await schedule_repo.upsert_day(master.id, day, start, end)

    is_overnight = end < start
    note = " (ночной график)" if is_overnight else ""

    await state.clear()

    overview_text, overview_kb = await _build_schedule_overview(session, master.id)
    await message.answer(
        f"✅ {WEEKDAYS[day]}: {start.strftime('%H:%M')}-{end.strftime('%H:%M')}{note}\n\n"
        + overview_text,
        reply_markup=overview_kb,
    )


# --- Breaks ---

def _breaks_keyboard(day: int, breaks: list) -> InlineKeyboardMarkup:  # type: ignore[type-arg]
    """Build breaks list keyboard for a given day."""
    buttons: list[list[InlineKeyboardButton]] = []
    for b in breaks:
        label = f" [{b.label}]" if b.label else ""
        text = f"{b.start_time.strftime('%H:%M')}-{b.end_time.strftime('%H:%M')}{label}"
        buttons.append([
            InlineKeyboardButton(text=text, callback_data="noop"),
            InlineKeyboardButton(
                text="❌",
                callback_data=ScheduleAction(
                    action="del_break", day=day, break_id=b.id
                ).pack(),
            ),
        ])
    buttons.append([
        InlineKeyboardButton(
            text="➕ Добавить перерыв",
            callback_data=ScheduleAction(action="add_break", day=day).pack(),
        )
    ])
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=ScheduleAction(action="view").pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def _show_breaks_screen(
    callback: CallbackQuery, session: AsyncSession, day: int
) -> None:
    """Show breaks list for a given day (reusable helper)."""
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Ошибка", show_alert=True)
        return

    schedule_repo = ScheduleRepository(session)
    template = await schedule_repo.get_day_template(master.id, day)

    if not template or not template.is_working:
        await callback.answer("Сначала настройте рабочий день", show_alert=True)
        return

    breaks_text = "Нет перерывов"
    if template.breaks:
        breaks_text = "\n".join(
            f"• {b.start_time.strftime('%H:%M')}-{b.end_time.strftime('%H:%M')}"
            + (f" [{b.label}]" if b.label else "")
            for b in template.breaks
        )

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"☕ <b>Перерывы — {WEEKDAYS[day]}</b>\n\n{breaks_text}",
        reply_markup=_breaks_keyboard(day, template.breaks),
    )


@router.callback_query(ScheduleAction.filter(F.action == "breaks"))
async def show_breaks(
    callback: CallbackQuery, callback_data: ScheduleAction, session: AsyncSession
) -> None:
    if callback_data.day is None:
        return
    await _show_breaks_screen(callback, session, callback_data.day)
    await callback.answer()


@router.callback_query(ScheduleAction.filter(F.action == "view"))
async def breaks_back_to_overview(
    callback: CallbackQuery, session: AsyncSession
) -> None:
    await schedule_overview(callback, session)


@router.callback_query(ScheduleAction.filter(F.action == "add_break"))
async def add_break_start(
    callback: CallbackQuery,
    callback_data: ScheduleAction,
    state: FSMContext,
) -> None:
    if callback_data.day is None:
        return
    await state.set_state(ScheduleSetup.setting_break_start)
    await state.update_data(editing_day=callback_data.day)
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=ScheduleAction(action="cancel").pack(),
        )
    ]])
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Добавление перерыва для <b>{WEEKDAYS[callback_data.day]}</b>\n\n"
        "Введите время перерыва в формате <code>HH:MM-HH:MM</code>\n"
        "Например: <code>13:00-14:00</code>",
        reply_markup=cancel_kb,
    )
    await callback.answer()


@router.message(ScheduleSetup.setting_break_start)
async def add_break_input(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.text:
        return

    text = message.text.strip()
    parts = text.split("-")
    if len(parts) != 2:
        await message.answer("Формат: <code>13:00-14:00</code>")
        return

    try:
        start = dt.datetime.strptime(parts[0].strip(), "%H:%M").time()
        end = dt.datetime.strptime(parts[1].strip(), "%H:%M").time()
    except ValueError:
        await message.answer("Неверный формат времени. Используйте <code>HH:MM-HH:MM</code>")
        return

    if start >= end:
        await message.answer("Время начала перерыва должно быть раньше времени конца.")
        return

    data = await state.get_data()
    day = data["editing_day"]

    master = await _get_master(session, message.from_user.id)  # type: ignore[union-attr]
    if not master:
        await message.answer("Ошибка: мастер не найден")
        await state.clear()
        return

    schedule_repo = ScheduleRepository(session)
    template = await schedule_repo.get_day_template(master.id, day)
    if not template or not template.is_working:
        await message.answer("Рабочий день не настроен.")
        await state.clear()
        return

    # Validate break is within working hours (only for non-overnight schedules)
    if (
        template.end_time > template.start_time
        and (start < template.start_time or end > template.end_time)
    ):
        await message.answer(
            f"Перерыв должен быть в пределах рабочего времени "
            f"({template.start_time.strftime('%H:%M')}-"
            f"{template.end_time.strftime('%H:%M')})."
        )
        return

    await schedule_repo.add_break(template.id, start, end)

    await state.clear()

    overview_text, overview_kb = await _build_schedule_overview(session, master.id)
    await message.answer(
        f"✅ Перерыв {start.strftime('%H:%M')}-{end.strftime('%H:%M')} добавлен.\n\n"
        + overview_text,
        reply_markup=overview_kb,
    )


@router.callback_query(ScheduleAction.filter(F.action == "del_break"))
async def delete_break(
    callback: CallbackQuery, callback_data: ScheduleAction, session: AsyncSession
) -> None:
    if callback_data.break_id is None or callback_data.day is None:
        await callback.answer("Ошибка", show_alert=True)
        return

    schedule_repo = ScheduleRepository(session)
    await schedule_repo.remove_break(callback_data.break_id)

    await _show_breaks_screen(callback, session, callback_data.day)
    await callback.answer("Перерыв удалён")
