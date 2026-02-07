from __future__ import annotations
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    bot_token: str
    bot_username: str = "gotimego_bot"
    database_url: str = "postgresql+asyncpg://timego:timego_dev@localhost:5432/timego"
    redis_url: str = "redis://localhost:6379/0"

    click_provider_token: str = ""
    payme_provider_token: str = ""

    yandex_geocoder_api_key: str = ""

    admin_ids: list[int] = []
    admin_group_id: int | None = None
    timezone: str = "Asia/Tashkent"

    admin_jwt_secret: str = "change-me-in-production"
    admin_dev_login: bool = True  # Allow login by telegram_id without widget (dev only)
    admin_cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:3001",
    ]

    @field_validator("admin_ids", mode="before")
    @classmethod
    def parse_admin_ids(cls, v: str | list[int]) -> list[int]:
        if isinstance(v, str):
            v = v.strip("[]")
            if not v:
                return []
            return [int(x.strip()) for x in v.split(",")]
        return v


settings = Settings()  # type: ignore[call-arg]
