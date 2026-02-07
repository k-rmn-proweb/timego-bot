from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.auth import create_access_token, verify_telegram_login
from src.api.config import settings
from src.api.deps import get_current_admin, get_session
from src.api.schemas.auth import AdminMe, DevLoginData, TelegramLoginData, TokenResponse
from src.bot.db.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/telegram", response_model=TokenResponse)
async def login_telegram(
    data: TelegramLoginData,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    login_data = data.model_dump()
    login_data["id"] = str(login_data["id"])
    login_data["auth_date"] = str(login_data["auth_date"])
    # Remove None values
    login_data = {k: v for k, v in login_data.items() if v is not None}

    if not verify_telegram_login(login_data, settings.bot_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Telegram login data",
        )

    if data.id not in settings.admin_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not an admin",
        )

    token = create_access_token(data.id)
    return TokenResponse(access_token=token)


@router.post("/dev-login", response_model=TokenResponse)
async def dev_login(
    data: DevLoginData,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    """Dev-only login by telegram_id (no widget verification)."""
    if not settings.admin_dev_login:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Dev login is disabled",
        )

    if data.telegram_id not in settings.admin_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not an admin",
        )

    token = create_access_token(data.telegram_id)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=AdminMe)
async def get_me(
    admin_id: int = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
) -> AdminMe:
    result = await session.execute(
        select(User).where(User.telegram_id == admin_id)
    )
    user = result.scalar_one_or_none()
    return AdminMe(
        telegram_id=admin_id,
        first_name=user.first_name if user else None,
        username=user.username if user else None,
    )
