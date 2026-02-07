from __future__ import annotations
from aiogram.fsm.state import State, StatesGroup


class ClientBooking(StatesGroup):
    viewing_master = State()
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    adding_note = State()
    confirming = State()
    paying = State()
