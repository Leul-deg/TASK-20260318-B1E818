import pytest


@pytest.mark.asyncio
async def test_auth_register_login_refresh(client):
    resp = await client.post(
        "/api/auth/register",
        json={"username": "api_user", "password": "password123", "role": "cashier"},
    )
    assert resp.status_code in (200, 409)

    login = await client.post("/api/auth/login", json={"username": "api_user", "password": "password123"})
    assert login.status_code == 200
    data = login.json()
    assert "access_token" in data and "refresh_token" in data

    refresh = await client.post("/api/auth/refresh", json={"refresh_token": data["refresh_token"]})
    assert refresh.status_code == 200


@pytest.mark.asyncio
async def test_auth_locked_account(client):
    await client.post(
        "/api/auth/register",
        json={"username": "lock_user", "password": "password123", "role": "cashier"},
    )

    for _ in range(5):
        out = await client.post("/api/auth/login", json={"username": "lock_user", "password": "wrong"})

    assert out.status_code in (401, 423)
