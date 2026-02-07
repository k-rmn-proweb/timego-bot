from __future__ import annotations

from httpx import AsyncClient

from src.api.auth import create_access_token, decode_access_token


async def test_create_and_decode_token():
    telegram_id = 123456789
    token = create_access_token(telegram_id)
    decoded = decode_access_token(token)
    assert decoded == telegram_id


async def test_decode_invalid_token():
    assert decode_access_token("invalid.token.here") is None


async def test_get_me(client: AsyncClient):
    response = await client.get("/auth/me")
    assert response.status_code == 200
    data = response.json()
    assert "telegram_id" in data
