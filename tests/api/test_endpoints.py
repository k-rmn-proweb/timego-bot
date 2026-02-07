from __future__ import annotations

from httpx import AsyncClient


async def test_dashboard_stats(client: AsyncClient):
    response = await client.get("/dashboard/stats")
    assert response.status_code == 200
    data = response.json()
    assert "stats" in data
    assert "bookings_trend" in data
    stats = data["stats"]
    assert "total_users" in stats
    assert "total_masters" in stats
    assert "total_bookings" in stats
    assert "total_revenue_formatted" in stats


async def test_list_users(client: AsyncClient):
    response = await client.get("/users", params={"offset": 0, "limit": 10})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)


async def test_list_users_with_role_filter(client: AsyncClient):
    response = await client.get("/users", params={"role": "client", "limit": 5})
    assert response.status_code == 200
    data = response.json()
    for user in data["items"]:
        assert user["role"] == "client"


async def test_get_user_not_found(client: AsyncClient):
    response = await client.get("/users/999999")
    assert response.status_code == 404


async def test_list_masters(client: AsyncClient):
    response = await client.get("/masters", params={"offset": 0, "limit": 10})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


async def test_get_master_not_found(client: AsyncClient):
    response = await client.get("/masters/999999")
    assert response.status_code == 404


async def test_list_bookings(client: AsyncClient):
    response = await client.get("/bookings", params={"offset": 0, "limit": 10})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


async def test_list_bookings_with_status_filter(client: AsyncClient):
    response = await client.get("/bookings", params={"status": "confirmed", "limit": 5})
    assert response.status_code == 200
    data = response.json()
    for booking in data["items"]:
        assert booking["status"] == "confirmed"


async def test_get_booking_not_found(client: AsyncClient):
    response = await client.get("/bookings/999999")
    assert response.status_code == 404


async def test_list_payments(client: AsyncClient):
    response = await client.get("/payments", params={"offset": 0, "limit": 10})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


async def test_get_payment_not_found(client: AsyncClient):
    response = await client.get("/payments/999999")
    assert response.status_code == 404


async def test_list_services(client: AsyncClient):
    response = await client.get("/services", params={"offset": 0, "limit": 10})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


async def test_list_subscriptions(client: AsyncClient):
    response = await client.get("/subscriptions", params={"offset": 0, "limit": 10})
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


async def test_list_plans(client: AsyncClient):
    response = await client.get("/subscriptions/plans")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
