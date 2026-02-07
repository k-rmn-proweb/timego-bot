from __future__ import annotations

import logging

import aiohttp
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import MasterMenu, ProfileAction
from src.bot.config import settings
from src.bot.db.models.master import Master
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.master import master_main_menu, profile_edit_keyboard, profile_view_keyboard
from src.bot.states.master import ProfileEdit
from src.bot.utils.html import escape_html

logger = logging.getLogger(__name__)

router = Router()

CANCEL_TEXT = "❌ Отмена"


async def _get_master(
    callback: CallbackQuery, session: AsyncSession,
) -> tuple[MasterRepository | None, Master | None]:
    if not callback.from_user:
        return None, None
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if not user:
        await callback.answer("Пользователь не найден", show_alert=True)
        return None, None
    master_repo = MasterRepository(session)
    master = await master_repo.get_by_user_id(user.id)
    if not master:
        await callback.answer("Вы не зарегистрированы как мастер", show_alert=True)
        return None, None
    return master_repo, master


async def _get_master_from_message(
    message: Message, session: AsyncSession,
) -> tuple[MasterRepository | None, Master | None]:
    if not message.from_user:
        return None, None
    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(message.from_user.id)
    if not user:
        return None, None
    master_repo = MasterRepository(session)
    master = await master_repo.get_by_user_id(user.id)
    if not master:
        return None, None
    return master_repo, master


async def _reverse_geocode(lat: float, lng: float) -> str | None:
    """Reverse geocode coordinates to address using Yandex Geocoder."""
    api_key = settings.yandex_geocoder_api_key
    if not api_key:
        return None

    url = "https://geocode-maps.yandex.ru/1.x/"
    params = {
        "apikey": api_key,
        "geocode": f"{lng},{lat}",
        "format": "json",
        "lang": "ru_RU",
        "kind": "house",
        "results": "1",
    }
    try:
        timeout = aiohttp.ClientTimeout(total=5)
        async with (
            aiohttp.ClientSession() as http,
            http.get(url, params=params, timeout=timeout) as resp,
        ):
            if resp.status == 200:
                data = await resp.json()
                members = (
                    data.get("response", {})
                    .get("GeoObjectCollection", {})
                    .get("featureMember", [])
                )
                if not members:
                    return None
                geo = members[0].get("GeoObject", {})
                meta = (
                    geo.get("metaDataProperty", {})
                    .get("GeocoderMetaData", {})
                    .get("Address", {})
                )
                components = meta.get("Components", [])
                # Собираем: город, район, улица, дом
                mapping: dict[str, str] = {}
                for comp in components:
                    mapping[comp.get("kind", "")] = comp.get("name", "")
                city = mapping.get("locality", "")
                district = mapping.get("district", "")
                street = mapping.get("street", "")
                house = mapping.get("house", "")
                parts = [p for p in (city, district, street, house) if p]
                if parts:
                    return ", ".join(parts)
                formatted: str | None = meta.get("formatted")
                return formatted
    except Exception:
        logger.exception("Reverse geocoding failed")
    return None


def _location_display(master: Master) -> str:
    if master.latitude and master.longitude:
        map_link = f"https://yandex.uz/maps/?pt={master.longitude},{master.latitude}&z=16"
        label = escape_html(master.location) or "На карте"
        return f'<a href="{map_link}">{label}</a>'
    return escape_html(master.location) or "—"


def _profile_text(master: Master) -> str:
    status = "✅ Активен" if master.is_active else "⏸️ Неактивен"
    return (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"<b>Имя:</b> {escape_html(master.display_name)}\n"
        f"<b>Описание:</b> {escape_html(master.description) or '—'}\n"
        f"<b>Локация:</b> {_location_display(master)}\n"
        f"<b>Ссылка:</b> <code>t.me/{settings.bot_username}?start=m_{master.slug}</code>\n"
        f"<b>Статус:</b> {status}\n"
    )


def _profile_kb(master: Master) -> InlineKeyboardMarkup:
    return profile_view_keyboard(is_active=master.is_active)


def _location_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📍 Отправить геолокацию", request_location=True)],
            [KeyboardButton(text=CANCEL_TEXT)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


# --- Main menu ---


@router.callback_query(MasterMenu.filter(F.action == "main"))
async def main_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    _, master = await _get_master(callback, session)
    if not master:
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"<b>{escape_html(master.display_name)}</b>, выберите раздел:",
        reply_markup=master_main_menu(),
    )
    await callback.answer()


# --- View / Edit menu ---


@router.callback_query(MasterMenu.filter(F.action == "profile"))
async def view_profile(callback: CallbackQuery, session: AsyncSession) -> None:
    _, master = await _get_master(callback, session)
    if not master:
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        _profile_text(master),
        reply_markup=_profile_kb(master),
        disable_web_page_preview=True,
    )
    await callback.answer()


@router.callback_query(ProfileAction.filter(F.action == "share_link"))
async def share_link(callback: CallbackQuery, session: AsyncSession) -> None:
    _, master = await _get_master(callback, session)
    if not master:
        return

    link = f"https://t.me/{settings.bot_username}?start=m_{master.slug}"

    location_line = ""
    if master.latitude and master.longitude:
        map_url = (
            f"https://yandex.uz/maps/"
            f"?pt={master.longitude},{master.latitude}&z=16"
        )
        loc_label = escape_html(master.location) or "На карте"
        location_line = f'📍 <a href="{map_url}">{loc_label}</a>\n\n'
    elif master.location:
        location_line = f"📍 {escape_html(master.location)}\n\n"

    text = (
        f"✨ <b>{escape_html(master.display_name)}</b>\n\n"
        f"{escape_html(master.description) or ''}\n\n"
        f"{location_line}"
        f'📅 <a href="{link}">Записаться</a>'
    )
    await callback.message.answer(  # type: ignore[union-attr]
        text,
        disable_web_page_preview=True,
    )
    await callback.answer("Перешлите это сообщение клиентам")


@router.callback_query(ProfileAction.filter(F.action == "edit"))
async def profile_edit_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    _, master = await _get_master(callback, session)
    if not master:
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        _profile_text(master) + "\nВыберите, что хотите изменить:",
        reply_markup=profile_edit_keyboard(),
        disable_web_page_preview=True,
    )
    await callback.answer()


@router.callback_query(ProfileAction.filter(F.action == "back"))
async def profile_back(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    _, master = await _get_master(callback, session)
    if not master:
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        _profile_text(master),
        reply_markup=_profile_kb(master),
        disable_web_page_preview=True,
    )
    await callback.answer()


# --- Toggle active ---


@router.callback_query(ProfileAction.filter(F.action == "toggle_active"))
async def toggle_active(callback: CallbackQuery, session: AsyncSession) -> None:
    master_repo, master = await _get_master(callback, session)
    if not master_repo or not master:
        return

    await master_repo.update(master, is_active=not master.is_active)
    status = "активирован" if master.is_active else "деактивирован"
    await callback.answer(f"Профиль {status}!", show_alert=True)

    await callback.message.edit_text(  # type: ignore[union-attr]
        _profile_text(master),
        reply_markup=_profile_kb(master),
        disable_web_page_preview=True,
    )


# --- Edit description ---


@router.callback_query(ProfileAction.filter(F.action == "edit_description"))
async def edit_description_start(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    _, master = await _get_master(callback, session)
    if not master:
        return

    await state.set_state(ProfileEdit.editing_field)
    await state.update_data(edit_field="description")
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=ProfileAction(action="back").pack(),
        )
    ]])
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Текущее описание: {escape_html(master.description) or '—'}\n\n"
        "Введите новое <b>описание</b> (до 500 символов):",
        reply_markup=cancel_kb,
    )
    await callback.answer()


# --- Edit location ---


@router.callback_query(ProfileAction.filter(F.action == "edit_location"))
async def edit_location_start(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    _, master = await _get_master(callback, session)
    if not master:
        return

    await state.set_state(ProfileEdit.editing_field)
    await state.update_data(edit_field="location")

    # Send reply keyboard with location button (separate message)
    await callback.message.answer(  # type: ignore[union-attr]
        "Нажмите кнопку ниже, чтобы отправить вашу геолокацию:",
        reply_markup=_location_keyboard(),
    )
    await callback.answer()


@router.message(ProfileEdit.editing_field, F.location)
async def profile_edit_location_geo(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    if data.get("edit_field") != "location":
        return

    master_repo, master = await _get_master_from_message(message, session)
    if not master or not master_repo:
        await state.clear()
        return

    lat = message.location.latitude  # type: ignore[union-attr]
    lng = message.location.longitude  # type: ignore[union-attr]

    # Reverse geocode to get address
    address = await _reverse_geocode(lat, lng)
    location_text = address or "📍 Геолокация"

    await master_repo.update(master, location=location_text, latitude=lat, longitude=lng)
    await state.clear()

    await message.answer(
        _profile_text(master) + "\n✅ Геолокация сохранена!",
        reply_markup=ReplyKeyboardRemove(),
        disable_web_page_preview=True,
    )
    await message.answer(
        "Вернуться в профиль:",
        reply_markup=_profile_kb(master),
    )


# --- Cancel location editing ---


@router.message(ProfileEdit.editing_field, F.text == CANCEL_TEXT)
async def profile_edit_cancel(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    if data.get("edit_field") != "location":
        return

    await state.clear()
    master_repo, master = await _get_master_from_message(message, session)

    await message.answer("Отменено.", reply_markup=ReplyKeyboardRemove())
    if master:
        await message.answer(
            _profile_text(master),
            reply_markup=_profile_kb(master),
            disable_web_page_preview=True,
        )


# --- Text input (description only) ---


@router.message(ProfileEdit.editing_field, F.text)
async def profile_edit_apply(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.text or not message.from_user:
        return

    data = await state.get_data()
    field = data.get("edit_field")

    # Location no longer accepts text — only geolocation
    if field == "location":
        await message.answer(
            "Пожалуйста, отправьте геолокацию кнопкой ниже, а не текст.",
            reply_markup=_location_keyboard(),
        )
        return

    master_repo, master = await _get_master_from_message(message, session)
    if not master or not master_repo:
        await state.clear()
        return

    value = message.text.strip()

    if field == "description":
        if len(value) > 500:
            await message.answer(
                "Описание слишком длинное. Максимум 500 символов. Попробуйте ещё:"
            )
            return
        await master_repo.update(master, description=value)
    else:
        await state.clear()
        return

    await state.clear()
    await message.answer(
        _profile_text(master) + "\n✅ Профиль обновлён!",
        reply_markup=_profile_kb(master),
        disable_web_page_preview=True,
    )
