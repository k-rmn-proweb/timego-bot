from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import OnboardingAction
from src.bot.config import settings
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.common import confirm_back_keyboard, skip_back_keyboard
from src.bot.services.notification_service import NotificationService
from src.bot.states.master import MasterOnboarding
from src.bot.utils.html import escape_html

router = Router()

SLUG_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,30}$")


def _generate_slug(name: str) -> str:
    """Generate a slug from display name."""
    # Simple transliteration for common cyrillic chars
    translit_map = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
        "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
        "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
        "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
        "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    }
    slug = ""
    for ch in name.lower():
        if ch in translit_map:
            slug += translit_map[ch]
        elif ch.isascii() and ch.isalnum():
            slug += ch
        elif ch in (" ", "-"):
            slug += "_"
    # Collapse multiple underscores
    slug = re.sub(r"_+", "_", slug).strip("_")
    return slug[:30] if slug else "master"


# --- Step 1: Name ---

@router.message(MasterOnboarding.waiting_for_name)
async def process_name(message: Message, state: FSMContext) -> None:
    if not message.text or len(message.text.strip()) < 2:
        await message.answer("Имя должно содержать минимум 2 символа. Попробуйте ещё раз:")
        return
    if len(message.text.strip()) > 100:
        await message.answer("Слишком длинное имя. Максимум 100 символов:")
        return

    name = message.text.strip()
    await state.update_data(display_name=name)
    await state.set_state(MasterOnboarding.waiting_for_avatar)
    await message.answer(
        f"Имя: <b>{escape_html(name)}</b>\n\n"
        "Отправьте <b>фото</b> для вашего профиля или нажмите «Пропустить»:",
        reply_markup=skip_back_keyboard(),
    )


# --- Step 2: Avatar ---

@router.message(MasterOnboarding.waiting_for_avatar, F.photo)
async def process_avatar(message: Message, state: FSMContext) -> None:
    photo = message.photo[-1]  # type: ignore[index]
    await state.update_data(avatar_file_id=photo.file_id)
    await state.set_state(MasterOnboarding.waiting_for_description)
    await message.answer(
        "Фото сохранено!\n\n"
        "Добавьте <b>описание</b> вашей деятельности (или «Пропустить»):",
        reply_markup=skip_back_keyboard(),
    )


@router.message(MasterOnboarding.waiting_for_avatar)
async def process_avatar_invalid(message: Message) -> None:
    await message.answer(
        "Пожалуйста, отправьте фотографию или нажмите «Пропустить»:",
        reply_markup=skip_back_keyboard(),
    )


# --- Step 3: Description ---

@router.message(MasterOnboarding.waiting_for_description)
async def process_description(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Введите текстовое описание или нажмите «Пропустить»:")
        return
    if len(message.text.strip()) > 500:
        await message.answer("Описание слишком длинное. Максимум 500 символов:")
        return

    await state.update_data(description=message.text.strip())
    data = await state.get_data()
    slug = _generate_slug(data["display_name"])
    await state.update_data(slug=slug)
    await state.set_state(MasterOnboarding.waiting_for_slug)
    await message.answer(
        f"Ваша ссылка для записи будет:\n"
        f"<code>t.me/{settings.bot_username}?start=m_{slug}</code>\n\n"
        "Хотите изменить? Введите новый slug (латиница, цифры, _).\n"
        "Или нажмите «Подтвердить»:",
        reply_markup=confirm_back_keyboard(),
    )


# --- Step 4: Slug ---

@router.message(MasterOnboarding.waiting_for_slug)
async def process_slug(message: Message, state: FSMContext, session: AsyncSession) -> None:
    if not message.text:
        return

    slug = message.text.strip().lower()
    if not SLUG_PATTERN.match(slug):
        await message.answer(
            "Slug должен содержать только латинские буквы, цифры и _ (3-30 символов).\n"
            "Попробуйте ещё раз:"
        )
        return

    master_repo = MasterRepository(session)
    if await master_repo.slug_exists(slug):
        await message.answer(
            f"Slug <code>{slug}</code> уже занят. Выберите другой:"
        )
        return

    await state.update_data(slug=slug)
    await message.answer(
        f"Ссылка будет: <code>t.me/{settings.bot_username}?start=m_{slug}</code>\n\n"
        "Нажмите «Подтвердить»:",
        reply_markup=confirm_back_keyboard(),
    )


# --- Skip handler ---

@router.callback_query(OnboardingAction.filter(F.action == "skip"))
async def onboarding_skip(callback: CallbackQuery, state: FSMContext) -> None:
    current_state = await state.get_state()

    if current_state == MasterOnboarding.waiting_for_avatar:
        await state.set_state(MasterOnboarding.waiting_for_description)
        await callback.message.edit_text(  # type: ignore[union-attr]
            "Добавьте <b>описание</b> вашей деятельности (или «Пропустить»):",
            reply_markup=skip_back_keyboard(),
        )
    elif current_state == MasterOnboarding.waiting_for_description:
        data = await state.get_data()
        slug = _generate_slug(data["display_name"])
        await state.update_data(slug=slug)
        await state.set_state(MasterOnboarding.waiting_for_slug)
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"Ваша ссылка для записи будет:\n"
            f"<code>t.me/{settings.bot_username}?start=m_{slug}</code>\n\n"
            "Хотите изменить? Введите новый slug.\n"
            "Или нажмите «Подтвердить»:",
            reply_markup=confirm_back_keyboard(),
        )

    await callback.answer()


# --- Back handler ---

@router.callback_query(OnboardingAction.filter(F.action == "back"))
async def onboarding_back(callback: CallbackQuery, state: FSMContext) -> None:
    current_state = await state.get_state()

    if current_state == MasterOnboarding.waiting_for_avatar:
        await state.set_state(MasterOnboarding.waiting_for_name)
        await callback.message.edit_text(  # type: ignore[union-attr]
            "Введите ваше <b>имя</b> (как вас будут видеть клиенты):"
        )
    elif current_state == MasterOnboarding.waiting_for_description:
        await state.set_state(MasterOnboarding.waiting_for_avatar)
        await callback.message.edit_text(  # type: ignore[union-attr]
            "Отправьте <b>фото</b> для вашего профиля или нажмите «Пропустить»:",
            reply_markup=skip_back_keyboard(),
        )
    elif current_state == MasterOnboarding.waiting_for_slug:
        await state.set_state(MasterOnboarding.waiting_for_description)
        await callback.message.edit_text(  # type: ignore[union-attr]
            "Добавьте <b>описание</b> вашей деятельности (или «Пропустить»):",
            reply_markup=skip_back_keyboard(),
        )

    await callback.answer()


# --- Confirm profile ---

@router.callback_query(OnboardingAction.filter(F.action == "confirm"))
async def onboarding_confirm(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    current_state = await state.get_state()

    if current_state == MasterOnboarding.waiting_for_slug:
        data = await state.get_data()
        slug = data.get("slug", "")

        if not slug:
            await callback.answer("Slug не задан!", show_alert=True)
            return

        master_repo = MasterRepository(session)
        if await master_repo.slug_exists(slug):
            await callback.answer("Этот slug уже занят!", show_alert=True)
            return

        user_repo = UserRepository(session)
        user = await user_repo.get_by_telegram_id(callback.from_user.id)
        if not user:
            await callback.answer("Ошибка: пользователь не найден", show_alert=True)
            return

        try:
            master = await master_repo.create_master(
                user_id=user.id,
                display_name=data["display_name"],
                slug=slug,
                description=data.get("description"),
                avatar_file_id=data.get("avatar_file_id"),
            )
        except IntegrityError:
            await session.rollback()
            await callback.answer(
                "Этот slug уже занят. Попробуйте другой.", show_alert=True
            )
            return

        await state.clear()
        await callback.message.edit_text(  # type: ignore[union-attr]
            "Ваш профиль отправлен на модерацию.\n\n"
            "После проверки вы получите персональную ссылку для клиентов.\n"
            "Модерация не займёт много времени.",
        )

        if callback.bot:
            notifier = NotificationService(callback.bot)
            await notifier.notify_admins_new_master(master)

    await callback.answer()
