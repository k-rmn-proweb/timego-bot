from __future__ import annotations
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import MasterMenu, ServiceAction
from src.bot.db.models.master import Master
from src.bot.db.repositories.booking_repo import BookingRepository
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.service_repo import ServiceRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.master import (
    duration_keyboard,
    master_main_menu,
    service_creation_nav,
    service_edit_fields_keyboard,
    service_view_keyboard,
    services_list_keyboard,
)
from src.bot.states.master import ServiceCreation, ServiceEdit
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs

router = Router()


async def _get_master(session: AsyncSession, telegram_id: int) -> Master | None:
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(telegram_id)
    if not user:
        return None
    master_repo = MasterRepository(session)
    return await master_repo.get_by_user_id(user.id)


# --- Services list ---

@router.callback_query(MasterMenu.filter(F.action == "services"))
async def services_list(callback: CallbackQuery, session: AsyncSession) -> None:
    master = await _get_master(session, callback.from_user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return

    service_repo = ServiceRepository(session)
    services = await service_repo.get_by_master(master.id, active_only=False)

    if not services:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "У вас пока нет услуг.\n\nДобавьте первую услугу:",
            reply_markup=services_list_keyboard([]),
        )
    else:
        items = [(s.id, s.name, s.is_active) for s in services]
        await callback.message.edit_text(  # type: ignore[union-attr]
            "📋 <b>Ваши услуги:</b>",
            reply_markup=services_list_keyboard(items),
        )
    await callback.answer()


# --- View service ---

@router.callback_query(ServiceAction.filter(F.action == "view"))
async def service_view(
    callback: CallbackQuery, callback_data: ServiceAction, session: AsyncSession
) -> None:
    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(callback_data.service_id)  # type: ignore[arg-type]
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    price_text = format_uzs(service.price) if service.price else "Не указана"
    deposit_text = "Нет"
    if service.deposit_amount:
        deposit_text = format_uzs(service.deposit_amount)
    elif service.deposit_percent:
        deposit_text = f"{service.deposit_percent}% от цены"

    rules_text = "Нет правил"
    if service.cancellation_rules:
        rules_lines = []
        for rule in sorted(service.cancellation_rules, key=lambda r: -r.hours_before):
            rules_lines.append(f"  За {rule.hours_before}ч — возврат {rule.refund_percent}%")
        rules_text = "\n".join(rules_lines)

    text = (
        f"<b>{escape_html(service.name)}</b>\n\n"
        f"Длительность: {service.duration_minutes} мин\n"
        f"Цена: {price_text}\n"
        f"Депозит: {deposit_text}\n\n"
        f"Правила отмены:\n{rules_text}"
    )
    status_text = "✅ Активна" if service.is_active else "⏸ Неактивна"
    text += f"\n\nСтатус: {status_text}"

    await callback.message.edit_text(  # type: ignore[union-attr]
        text, reply_markup=service_view_keyboard(service.id, service.is_active)
    )
    await callback.answer()


# --- Toggle service active/inactive ---

@router.callback_query(ServiceAction.filter(F.action == "toggle"))
async def service_toggle(
    callback: CallbackQuery, callback_data: ServiceAction, session: AsyncSession
) -> None:
    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(callback_data.service_id)  # type: ignore[arg-type]
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    await service_repo.update(service, is_active=not service.is_active)
    status = "активирована" if service.is_active else "деактивирована"
    await callback.answer(f"Услуга {status}!", show_alert=True)

    # Refresh view
    await service_view(callback, callback_data, session)


# --- Delete service: confirmation ---

@router.callback_query(ServiceAction.filter(F.action == "delete"))
async def service_delete_ask(
    callback: CallbackQuery, callback_data: ServiceAction, session: AsyncSession
) -> None:
    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(callback_data.service_id)  # type: ignore[arg-type]
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    booking_repo = BookingRepository(session)
    active_count = await booking_repo.count_active_for_service(service.id)

    warning = ""
    if active_count > 0:
        warning = f"\n\n⚠️ У этой услуги {active_count} активных записей!"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Да, удалить",
                callback_data=ServiceAction(
                    action="confirm_delete", service_id=service.id
                ).pack(),
            ),
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data=ServiceAction(
                    action="view", service_id=service.id
                ).pack(),
            ),
        ]
    ])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Вы уверены, что хотите удалить услугу "
        f"<b>«{escape_html(service.name)}»</b>?{warning}\n\n"
        "Это действие нельзя отменить.",
        reply_markup=kb,
    )
    await callback.answer()


@router.callback_query(ServiceAction.filter(F.action == "confirm_delete"))
async def service_delete_confirm(
    callback: CallbackQuery, callback_data: ServiceAction, session: AsyncSession
) -> None:
    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(callback_data.service_id)  # type: ignore[arg-type]
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    name = service.name
    await service_repo.delete(service)
    await callback.answer(f"Услуга «{name}» удалена!", show_alert=True)

    # Return to services list
    await services_list(callback, session)


# --- Edit service: choose field ---

@router.callback_query(ServiceAction.filter(F.action == "edit"))
async def service_edit_start(
    callback: CallbackQuery, callback_data: ServiceAction, session: AsyncSession
) -> None:
    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(callback_data.service_id)  # type: ignore[arg-type]
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Редактирование <b>«{escape_html(service.name)}»</b>\n\n"
        "Выберите что изменить:",
        reply_markup=service_edit_fields_keyboard(service.id),
    )
    await callback.answer()


# --- Edit: name ---

@router.callback_query(ServiceAction.filter(F.action == "cancel_edit"))
async def service_edit_cancel(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    service_id = data.get("edit_service_id")
    await state.clear()
    if service_id:
        cb_data = ServiceAction(action="view", service_id=service_id)
        await service_view(callback, cb_data, session)
    else:
        await callback.answer("Отменено")
        await services_list(callback, session)


def _edit_cancel_kb(service_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=ServiceAction(action="cancel_edit", service_id=service_id).pack(),
        )
    ]])


@router.callback_query(ServiceAction.filter(F.action == "edit_name"))
async def service_edit_name_start(
    callback: CallbackQuery, callback_data: ServiceAction, state: FSMContext
) -> None:
    await state.set_state(ServiceEdit.editing_field)
    await state.update_data(
        edit_service_id=callback_data.service_id,
        edit_field="name",
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Введите новое <b>название</b> услуги:",
        reply_markup=_edit_cancel_kb(callback_data.service_id),  # type: ignore[arg-type]
    )
    await callback.answer()


# --- Edit: duration ---

@router.callback_query(ServiceAction.filter(F.action == "edit_duration"))
async def service_edit_duration_start(
    callback: CallbackQuery, callback_data: ServiceAction, state: FSMContext
) -> None:
    await state.set_state(ServiceEdit.editing_field)
    await state.update_data(
        edit_service_id=callback_data.service_id,
        edit_field="duration",
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Выберите новую <b>длительность</b>:",
        reply_markup=duration_keyboard(cancel_action="cancel_edit"),
    )
    await callback.answer()


# --- Edit: price ---

@router.callback_query(ServiceAction.filter(F.action == "edit_price"))
async def service_edit_price_start(
    callback: CallbackQuery, callback_data: ServiceAction, state: FSMContext
) -> None:
    await state.set_state(ServiceEdit.editing_field)
    await state.update_data(
        edit_service_id=callback_data.service_id,
        edit_field="price",
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Введите новую <b>цену</b> в UZS (число) или 0 (без цены):",
        reply_markup=_edit_cancel_kb(callback_data.service_id),  # type: ignore[arg-type]
    )
    await callback.answer()


# --- Edit: deposit ---

@router.callback_query(ServiceAction.filter(F.action == "edit_deposit"))
async def service_edit_deposit_start(
    callback: CallbackQuery, callback_data: ServiceAction, state: FSMContext
) -> None:
    await state.set_state(ServiceEdit.editing_field)
    await state.update_data(
        edit_service_id=callback_data.service_id,
        edit_field="deposit",
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Введите новую сумму <b>депозита</b> в UZS или 0 (без депозита):",
        reply_markup=_edit_cancel_kb(callback_data.service_id),  # type: ignore[arg-type]
    )
    await callback.answer()


# --- Edit: handle duration callback in editing state ---

@router.callback_query(ServiceEdit.editing_field, F.data.startswith("dur_"))
async def service_edit_duration_apply(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    if data.get("edit_field") != "duration":
        await callback.answer()
        return

    raw = callback.data.split("_", 1)[1]  # type: ignore[union-attr]
    if raw == "custom":
        service_id = data["edit_service_id"]
        await state.update_data(edit_field="duration_custom")
        await callback.message.edit_text(  # type: ignore[union-attr]
            "Введите <b>длительность</b> в минутах (от 1 до 480):",
            reply_markup=_edit_cancel_kb(service_id),
        )
        await callback.answer()
        return

    duration = int(raw)
    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(data["edit_service_id"])
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        await state.clear()
        return

    await service_repo.update(service, duration_minutes=duration)
    await state.clear()
    await callback.answer(f"Длительность изменена на {duration} мин!", show_alert=True)

    # Show updated service
    cb_data = ServiceAction(action="view", service_id=service.id)
    await service_view(callback, cb_data, session)


# --- Edit: handle text input for name/price/deposit ---

@router.message(ServiceEdit.editing_field)
async def service_edit_apply(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.text:
        return

    data = await state.get_data()
    service_id = data.get("edit_service_id")
    field = data.get("edit_field")

    if not service_id:
        await message.answer("Ошибка: услуга не выбрана.")
        await state.clear()
        return

    service_repo = ServiceRepository(session)
    service = await service_repo.get_by_id(int(service_id))
    if not service:
        await message.answer("Услуга не найдена.")
        await state.clear()
        return

    text = message.text.strip()

    if field == "name":
        if len(text) < 2:
            await message.answer("Название должно быть минимум 2 символа:")
            return
        if len(text) > 100:
            await message.answer("Максимум 100 символов:")
            return
        await service_repo.update(service, name=text)
        await state.clear()
        await message.answer(f"✅ Название изменено на <b>«{escape_html(text)}»</b>")

    elif field == "price":
        try:
            price = int(text.replace(" ", "").replace(",", ""))
        except ValueError:
            await message.answer("Введите число (цену в UZS):")
            return
        if price < 0:
            await message.answer("Цена не может быть отрицательной:")
            return
        price_tiyin = price * 100 if price > 0 else None
        await service_repo.update(service, price=price_tiyin)
        await state.clear()
        price_display = format_uzs(price_tiyin) if price_tiyin else "Не указана"
        await message.answer(f"✅ Цена изменена: {price_display}")

    elif field == "deposit":
        try:
            deposit = int(text.replace(" ", "").replace(",", ""))
        except ValueError:
            await message.answer("Введите число (депозит в UZS):")
            return
        if deposit < 0:
            await message.answer("Депозит не может быть отрицательным:")
            return
        deposit_tiyin = deposit * 100 if deposit > 0 else None
        await service_repo.update(service, deposit_amount=deposit_tiyin)
        await state.clear()
        deposit_display = format_uzs(deposit_tiyin) if deposit_tiyin else "Нет"
        await message.answer(f"✅ Депозит изменён: {deposit_display}")

    elif field == "duration_custom":
        try:
            duration = int(text)
        except ValueError:
            await message.answer("Введите число (длительность в минутах от 1 до 480):")
            return
        if duration < 1 or duration > 480:
            await message.answer("Длительность должна быть от 1 до 480 минут:")
            return
        await service_repo.update(service, duration_minutes=duration)
        await state.clear()
        await message.answer(f"✅ Длительность изменена на {duration} мин!")

    else:
        await state.clear()
        await message.answer("Ошибка редактирования.")
        return

    # Show updated service view
    from src.bot.keyboards.master import service_view_keyboard
    price_text = format_uzs(service.price) if service.price else "Не указана"
    deposit_text = "Нет"
    if service.deposit_amount:
        deposit_text = format_uzs(service.deposit_amount)
    elif service.deposit_percent:
        deposit_text = f"{service.deposit_percent}% от цены"

    rules_text = "Нет правил"
    if service.cancellation_rules:
        rules_lines = []
        for rule in sorted(service.cancellation_rules, key=lambda r: -r.hours_before):
            rules_lines.append(f"  За {rule.hours_before}ч — возврат {rule.refund_percent}%")
        rules_text = "\n".join(rules_lines)

    status_text = "✅ Активна" if service.is_active else "⏸ Неактивна"
    view_text = (
        f"<b>{escape_html(service.name)}</b>\n\n"
        f"Длительность: {service.duration_minutes} мин\n"
        f"Цена: {price_text}\n"
        f"Депозит: {deposit_text}\n\n"
        f"Правила отмены:\n{rules_text}\n\n"
        f"Статус: {status_text}"
    )
    await message.answer(
        view_text,
        reply_markup=service_view_keyboard(service.id, service.is_active),
    )


# --- Cancel adding service ---

@router.callback_query(ServiceAction.filter(F.action == "cancel_add"))
async def service_add_cancel(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    await state.clear()
    await callback.answer("Отменено")
    await services_list(callback, session)


# --- Back navigation during service creation ---

@router.callback_query(ServiceAction.filter(F.action == "back_to_name"))
async def back_to_name(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ServiceCreation.waiting_for_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Создание новой услуги.\n\nВведите <b>название</b> услуги:",
        reply_markup=service_creation_nav(),
    )
    await callback.answer()


@router.callback_query(ServiceAction.filter(F.action == "back_to_duration"))
async def back_to_duration(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ServiceCreation.waiting_for_duration)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Выберите <b>длительность</b> услуги:",
        reply_markup=duration_keyboard(back_action="back_to_name"),
    )
    await callback.answer()


@router.callback_query(ServiceAction.filter(F.action == "back_to_price"))
async def back_to_price(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ServiceCreation.waiting_for_price)
    data = await state.get_data()
    duration = data.get("duration_minutes", "?")
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Длительность: {duration} мин\n\n"
        "Введите <b>цену</b> в UZS (только число) или отправьте 0 чтобы не указывать:",
        reply_markup=service_creation_nav(back_action="back_to_duration"),
    )
    await callback.answer()


@router.callback_query(ServiceAction.filter(F.action == "back_to_deposit"))
async def back_to_deposit(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ServiceCreation.waiting_for_deposit)
    data = await state.get_data()
    price_tiyin = data.get("price")
    price_text = format_uzs(price_tiyin) if price_tiyin else "Не указана"
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Цена: {price_text}\n\n"
        "Введите сумму <b>депозита</b> в UZS или 0 (без депозита):",
        reply_markup=service_creation_nav(back_action="back_to_price"),
    )
    await callback.answer()


# --- Add service: start ---

@router.callback_query(ServiceAction.filter(F.action == "add"))
async def service_add_start(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ServiceCreation.waiting_for_name)
    await state.update_data(cancellation_rules=[])
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Создание новой услуги.\n\nВведите <b>название</b> услуги:",
        reply_markup=service_creation_nav(),
    )
    await callback.answer()


# --- Service name ---

@router.message(ServiceCreation.waiting_for_name)
async def service_name(message: Message, state: FSMContext) -> None:
    if not message.text or len(message.text.strip()) < 2:
        await message.answer("Название должно быть минимум 2 символа:")
        return
    if len(message.text.strip()) > 100:
        await message.answer("Максимум 100 символов:")
        return

    await state.update_data(service_name=message.text.strip())
    await state.set_state(ServiceCreation.waiting_for_duration)
    await message.answer(
        "Выберите <b>длительность</b> услуги:",
        reply_markup=duration_keyboard(back_action="back_to_name"),
    )


# --- Service duration ---

@router.callback_query(ServiceCreation.waiting_for_duration, F.data.startswith("dur_"))
async def service_duration(callback: CallbackQuery, state: FSMContext) -> None:
    raw = callback.data.split("_", 1)[1]  # type: ignore[union-attr]
    if raw == "custom":
        await callback.message.edit_text(  # type: ignore[union-attr]
            "Введите <b>длительность</b> в минутах (от 1 до 480):",
            reply_markup=service_creation_nav(back_action="back_to_duration"),
        )
        await callback.answer()
        return

    duration = int(raw)
    await state.update_data(duration_minutes=duration)
    await state.set_state(ServiceCreation.waiting_for_price)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Длительность: {duration} мин\n\n"
        "Введите <b>цену</b> в UZS (только число) или отправьте 0 чтобы не указывать:",
        reply_markup=service_creation_nav(back_action="back_to_duration"),
    )
    await callback.answer()


@router.message(ServiceCreation.waiting_for_duration)
async def service_duration_text(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    try:
        duration = int(message.text.strip())
    except ValueError:
        await message.answer("Введите число (длительность в минутах от 1 до 480):")
        return
    if duration < 1 or duration > 480:
        await message.answer("Длительность должна быть от 1 до 480 минут:")
        return

    await state.update_data(duration_minutes=duration)
    await state.set_state(ServiceCreation.waiting_for_price)
    await message.answer(
        f"Длительность: {duration} мин\n\n"
        "Введите <b>цену</b> в UZS (только число) или отправьте 0 чтобы не указывать:",
        reply_markup=service_creation_nav(back_action="back_to_duration"),
    )


# --- Service price ---

@router.message(ServiceCreation.waiting_for_price)
async def service_price(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    try:
        price = int(message.text.strip().replace(" ", "").replace(",", ""))
    except ValueError:
        await message.answer("Введите число (цену в UZS):")
        return

    if price < 0:
        await message.answer("Цена не может быть отрицательной:")
        return

    price_tiyin = price * 100 if price > 0 else None
    await state.update_data(price=price_tiyin)
    await state.set_state(ServiceCreation.waiting_for_deposit)

    if price > 0:
        await message.answer(
            f"Цена: {format_uzs(price_tiyin) if price_tiyin else 'Не указана'}\n\n"
            "Введите сумму <b>депозита</b> в UZS или 0 (без депозита):",
            reply_markup=service_creation_nav(back_action="back_to_price"),
        )
    else:
        await state.update_data(deposit_amount=None)
        await state.set_state(ServiceCreation.waiting_for_cancellation_rules)
        await message.answer(
            "Хотите добавить <b>правило отмены</b>?\n\n"
            "Формат: <code>часы процент</code> (например: <code>24 100</code> — за 24ч возврат 100%)\n\n"
            "Отправьте правило или напишите <b>нет</b>:",
            reply_markup=service_creation_nav(back_action="back_to_price"),
        )


# --- Service deposit ---

@router.message(ServiceCreation.waiting_for_deposit)
async def service_deposit(message: Message, state: FSMContext) -> None:
    if not message.text:
        return
    try:
        deposit = int(message.text.strip().replace(" ", "").replace(",", ""))
    except ValueError:
        await message.answer("Введите число (депозит в UZS):")
        return

    if deposit < 0:
        await message.answer("Депозит не может быть отрицательным:")
        return

    deposit_tiyin = deposit * 100 if deposit > 0 else None
    await state.update_data(deposit_amount=deposit_tiyin)
    await state.set_state(ServiceCreation.waiting_for_cancellation_rules)
    await message.answer(
        "Хотите добавить <b>правило отмены</b>?\n\n"
        "Формат: <code>часы процент</code> (например: <code>24 100</code> — за 24ч возврат 100%)\n\n"
        "Отправьте правило или напишите <b>нет</b>:",
        reply_markup=service_creation_nav(back_action="back_to_deposit"),
    )


# --- Cancellation rules ---

@router.message(ServiceCreation.waiting_for_cancellation_rules)
async def service_cancellation(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if not message.text:
        return

    text = message.text.strip().lower()
    if text in ("нет", "no", "0", "-"):
        return await _confirm_service(message, state, session)

    parts = text.split()
    if len(parts) != 2:
        await message.answer(
            "Формат: <code>часы процент</code>\nНапример: <code>24 100</code>\n"
            "Или напишите <b>нет</b>:"
        )
        return

    try:
        hours = int(parts[0])
        percent = int(parts[1])
    except ValueError:
        await message.answer("Введите два числа: часы и процент возврата:")
        return

    if hours < 0 or percent < 0 or percent > 100:
        await message.answer("Часы >= 0, процент от 0 до 100:")
        return

    data = await state.get_data()
    rules: list[list[int]] = data.get("cancellation_rules", [])
    rules.append([hours, percent])
    await state.update_data(cancellation_rules=rules)

    await message.answer(
        f"Правило добавлено: за {hours}ч — возврат {percent}%\n\n"
        "Добавить ещё правило? Или напишите <b>нет</b> для завершения:",
        reply_markup=service_creation_nav(back_action="back_to_deposit"),
    )


async def _confirm_service(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()

    master = await _get_master(session, message.from_user.id)  # type: ignore[union-attr]
    if not master:
        await message.answer("Ошибка: мастер не найден.")
        await state.clear()
        return

    rules = [(r[0], r[1]) for r in data.get("cancellation_rules", [])]

    service_repo = ServiceRepository(session)
    service = await service_repo.create_with_rules(
        master_id=master.id,
        name=data["service_name"],
        duration_minutes=data["duration_minutes"],
        price=data.get("price"),
        deposit_amount=data.get("deposit_amount"),
        rules=rules or None,
    )

    price_text = format_uzs(service.price) if service.price else "Не указана"
    deposit_text = format_uzs(service.deposit_amount) if service.deposit_amount else "Нет"
    rules_text = "\n".join(
        f"  За {r[0]}ч — {r[1]}%" for r in rules
    ) if rules else "Нет"

    await state.clear()
    await message.answer(
        f"✅ Услуга создана!\n\n"
        f"<b>{escape_html(service.name)}</b>\n"
        f"Длительность: {service.duration_minutes} мин\n"
        f"Цена: {price_text}\n"
        f"Депозит: {deposit_text}\n"
        f"Правила отмены:\n{rules_text}",
        reply_markup=master_main_menu(),
    )
