from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class UserRead(BaseModel):
    id: int
    telegram_id: int
    username: str | None
    first_name: str
    last_name: str | None
    language_code: str
    role: str
    is_blocked: bool
    created_at: datetime

    class Config:
        from_attributes = True
