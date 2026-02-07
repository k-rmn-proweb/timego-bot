from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from src.bot.callbacks.master import RejectedMasterAction, RoleSelect
from src.bot.constants import UserRole
from src.bot.db.models.master import Master
from src.bot.db.repositories.master_repo import MasterRepository
from src.bot.db.repositories.service_repo import ServiceRepository
from src.bot.db.repositories.user_repo import UserRepository
from src.bot.keyboards.client import services_keyboard
from src.bot.keyboards.common import rejected_retry_keyboard, role_selection_keyboard
from src.bot.keyboards.master import master_main_menu
from src.bot.states.master import MasterOnboarding
from src.bot.utils.deep_link import parse_deep_link
from src.bot.utils.html import escape_html
from src.bot.utils.money import format_uzs

router = Router()


def _format_location(master: Master) -> str:
    if not master.location:
        return ""
    if master.latitude and master.longitude:
        map_link = f"https://yandex.uz/maps/?pt={master.longitude},{master.latitude}&z=16"
        return f'📍 <a href="{map_link}">{escape_html(master.location)}</a>\n'
    return f"📍 {escape_html(master.location)}\n"


@router.message(CommandStart(deep_link=True))
async def cmd_start_deep_link(
    message: Message, command: CommandObject, session: AsyncSession
) -> None:
    """Handle /start with deep link payload."""
    payload = command.args
    if not payload:
        await cmd_start(message, session)
        return

    parsed = parse_deep_link(payload)
    if parsed is None:
        await cmd_start(message, session)
        return

    link_type, slug = parsed
    if link_type == "master":
        master_repo = MasterRepository(session)
        master = await master_repo.get_by_slug(slug)
        if master and master.is_active and master.is_onboarded and master.is_approved:
            # Ensure user exists
            user_repo = UserRepository(session)
            await user_repo.get_or_create(
                telegram_id=message.from_user.id,  # type: ignore[union-attr]
                first_name=message.from_user.first_name,  # type: ignore[union-attr]
                last_name=getattr(message.from_user, "last_name", None),
                username=getattr(message.from_user, "username", None),
            )

            # Load master's services
            service_repo = ServiceRepository(session)
            service_list = await service_repo.get_by_master(master.id)

            if not service_list:
                location_line = _format_location(master)
                text = (
                    f"<b>{escape_html(master.display_name)}</b>\n"
                    f"{escape_html(master.description) or ''}\n"
                    f"{location_line}\n"
                    "У мастера пока нет доступных услуг."
                )
                if master.avatar_file_id:
                    await message.answer_photo(
                        photo=master.avatar_file_id,
                        caption=text,
                    )
                else:
                    await message.answer(text)
                return

            # Build service tuples: (id, name, price_display)
            services_data = [
                (
                    s.id,
                    s.name,
                    format_uzs(s.price) if s.price else "Цена не указана",
                )
                for s in service_list
            ]
            kb = services_keyboard(services_data, master.id)
            location_line = _format_location(master)
            text = (
                f"<b>{escape_html(master.display_name)}</b>\n"
                f"{escape_html(master.description) or ''}\n"
                f"{location_line}\n"
                "Выберите услугу для записи:"
            )
            if master.avatar_file_id:
                await message.answer_photo(
                    photo=master.avatar_file_id,
                    caption=text,
                    reply_markup=kb,
                )
            else:
                await message.answer(text, reply_markup=kb)
            return
        else:
            await message.answer("Мастер не найден или профиль неактивен.")
            return

    await cmd_start(message, session)
    return


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    """Handle /start without deep link."""
    if not message.from_user:
        return

    user_repo = UserRepository(session)
    user, _ = await user_repo.get_or_create(
        telegram_id=message.from_user.id,
        first_name=message.from_user.first_name,
        last_name=message.from_user.last_name,
        username=message.from_user.username,
    )

    # Check if user is already a master
    if user.role == UserRole.MASTER:
        master_repo = MasterRepository(session)
        master = await master_repo.get_by_user_id(user.id)
        if master and master.is_onboarded:
            if not master.is_approved and master.is_active:
                # Pending moderation
                await message.answer(
                    "Ваш профиль находится на модерации.\n"
                    "Мы сообщим, когда проверка будет завершена.",
                )
                return
            if not master.is_approved and not master.is_active:
                # Rejected
                await message.answer(
                    "Ваш профиль не прошёл модерацию.\n\n"
                    "Вы можете зарегистрироваться заново.",
                    reply_markup=rejected_retry_keyboard(),
                )
                return
            await message.answer(
                f"С возвращением, <b>{escape_html(master.display_name)}</b>!",
                reply_markup=master_main_menu(),
            )
            return

    await message.answer(
        "Добро пожаловать в <b>TimeGo</b>!\n\n"
        "Онлайн-запись для мастеров — просто и удобно.\n\n"
        "Кто вы?",
        reply_markup=role_selection_keyboard(),
    )


@router.callback_query(RoleSelect.filter(F.role == "master"))
async def role_master(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    """User selected 'I am a master' role."""
    if not callback.from_user or not callback.message:
        return

    user_repo = UserRepository(session)
    user, _ = await user_repo.get_or_create(
        telegram_id=callback.from_user.id,
        first_name=callback.from_user.first_name,
        last_name=callback.from_user.last_name,
        username=callback.from_user.username,
    )

    # Check if already a master
    master_repo = MasterRepository(session)
    master = await master_repo.get_by_user_id(user.id)
    if master and master.is_onboarded:
        if not master.is_approved and master.is_active:
            await callback.message.edit_text(  # type: ignore[union-attr]
                "Ваш профиль находится на модерации.\n"
                "Мы сообщим, когда проверка будет завершена.",
            )
            await callback.answer()
            return
        if not master.is_approved and not master.is_active:
            await callback.message.edit_text(  # type: ignore[union-attr]
                "Ваш профиль не прошёл модерацию.\n\n"
                "Вы можете зарегистрироваться заново.",
                reply_markup=rejected_retry_keyboard(),
            )
            await callback.answer()
            return
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"Вы уже зарегистрированы как мастер, <b>{escape_html(master.display_name)}</b>!",
            reply_markup=master_main_menu(),
        )
        await callback.answer()
        return

    # Start onboarding
    await user_repo.update(user, role=UserRole.MASTER)
    await state.set_state(MasterOnboarding.waiting_for_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Отлично! Давайте создадим ваш профиль мастера.\n\n"
        "Введите ваше <b>имя</b> (как вас будут видеть клиенты):"
    )
    await callback.answer()


@router.callback_query(RejectedMasterAction.filter(F.action == "retry"))
async def retry_after_rejection(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    """Rejected master wants to re-register."""
    if not callback.from_user or not callback.message:
        return

    user_repo = UserRepository(session)
    user = await user_repo.get_by_telegram_id(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка", show_alert=True)
        return

    # Delete old rejected master record
    master_repo = MasterRepository(session)
    master = await master_repo.get_by_user_id(user.id)
    if master:
        await master_repo.delete(master)

    await state.set_state(MasterOnboarding.waiting_for_name)
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Давайте создадим ваш профиль заново.\n\n"
        "Введите ваше <b>имя</b> (как вас будут видеть клиенты):"
    )
    await callback.answer()


@router.callback_query(RoleSelect.filter(F.role == "client"))
async def role_client(callback: CallbackQuery) -> None:
    """User selected 'I want to book' role."""
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Чтобы записаться к мастеру, перейдите по его персональной ссылке.\n\n"
        "Попросите мастера отправить вам ссылку для записи."
    )
    await callback.answer()
