from __future__ import annotations

from pydantic import BaseModel


class TelegramLoginData(BaseModel):
    id: int
    first_name: str
    last_name: str | None = None
    username: str | None = None
    photo_url: str | None = None
    auth_date: int
    hash: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class DevLoginData(BaseModel):
    telegram_id: int


class AdminMe(BaseModel):
    telegram_id: int
    first_name: str | None = None
    username: str | None = None
