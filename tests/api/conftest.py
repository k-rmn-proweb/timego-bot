from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.api.app import create_app
from src.api.auth import create_access_token
from src.api.deps import get_current_admin, get_session
from src.bot.config import settings

ADMIN_TELEGRAM_ID = settings.admin_ids[0] if settings.admin_ids else 123456789


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def db_engine():
    """Create a fresh engine per test to avoid cross-loop issues."""
    eng = create_async_engine(settings.database_url, echo=False)
    yield eng
    await eng.dispose()


@pytest.fixture
async def db_session_factory(db_engine):
    return async_sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture
async def app(db_session_factory):
    application = create_app()

    async def override_get_session() -> AsyncGenerator:
        async with db_session_factory() as session:
            yield session

    async def override_get_current_admin() -> int:
        return ADMIN_TELEGRAM_ID

    application.dependency_overrides[get_session] = override_get_session
    application.dependency_overrides[get_current_admin] = override_get_current_admin
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
async def client(app) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test/api") as ac:
        yield ac


@pytest.fixture
def admin_token() -> str:
    return create_access_token(ADMIN_TELEGRAM_ID)


@pytest.fixture
def auth_headers(admin_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}
