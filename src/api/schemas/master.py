from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from src.api.schemas.service import ServiceRead


class MasterRead(BaseModel):
    id: int
    user_id: int
    display_name: str
    slug: str
    description: str | None
    is_active: bool
    is_approved: bool
    is_onboarded: bool
    location: str | None
    timezone: str
    emergency_cancel_count: int
    created_at: datetime

    # Joined from User
    telegram_id: int | None = None
    username: str | None = None

    class Config:
        from_attributes = True


class ScheduleTemplateRead(BaseModel):
    id: int
    day_of_week: int
    start_time: str
    end_time: str
    is_working: bool

    class Config:
        from_attributes = True


class ScheduleBreakRead(BaseModel):
    id: int
    start_time: str
    end_time: str
    label: str | None

    class Config:
        from_attributes = True


class MasterDetail(MasterRead):
    services: list[ServiceRead] = []
    schedule: list[ScheduleTemplateRead] = []
