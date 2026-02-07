from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class MasterOnboarding(StatesGroup):
    waiting_for_name = State()
    waiting_for_avatar = State()
    waiting_for_description = State()
    waiting_for_slug = State()
    confirm_profile = State()


class ServiceCreation(StatesGroup):
    waiting_for_name = State()
    waiting_for_duration = State()
    waiting_for_price = State()
    waiting_for_deposit = State()
    waiting_for_cancellation_rules = State()
    confirm_service = State()


class ServiceEdit(StatesGroup):
    choosing_field = State()
    editing_field = State()


class ProfileEdit(StatesGroup):
    editing_field = State()


class ScheduleSetup(StatesGroup):
    selecting_days = State()
    setting_hours = State()
    setting_break_start = State()
    setting_break_end = State()
    confirm_schedule = State()


class BookingNote(StatesGroup):
    waiting_for_note = State()


class MasterReschedule(StatesGroup):
    choosing_date = State()
    choosing_time = State()


class ExceptionSetup(StatesGroup):
    selecting_date = State()
    choosing_type = State()
    setting_custom_start = State()
    setting_custom_end = State()
    setting_reason = State()
    confirm_exception = State()
