from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.auth import decode_access_token
from src.api.config import settings
from src.bot.db.base import create_engine, create_session_factory

_engine = create_engine(settings.database_url)
_session_factory = create_session_factory(_engine)

security = HTTPBearer()


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with _session_factory() as session:
        yield session


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> int:
    """Validate JWT and return admin telegram_id."""
    telegram_id = decode_access_token(credentials.credentials)
    if telegram_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    if telegram_id not in settings.admin_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not an admin",
        )
    return telegram_id
