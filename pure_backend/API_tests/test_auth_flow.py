from datetime import datetime, timezone

import pytest


def _suffix() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")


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

    out = await client.post("/api/auth/login", json={"username": "lock_user", "password": "wrong"})
    for _ in range(5):
        out = await client.post("/api/auth/login", json={"username": "lock_user", "password": "wrong"})

    assert out.status_code in (401, 423)


@pytest.mark.asyncio
async def test_get_current_user_profile(client):
    await client.post(
        "/api/auth/register",
        json={"username": "profile_user", "password": "password123", "role": "cashier"},
    )
    login = await client.post("/api/auth/login", json={"username": "profile_user", "password": "password123"})
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    data = me.json()
    assert "username" in data
    assert "role" in data


@pytest.mark.asyncio
async def test_update_current_user_profile(client):
    await client.post(
        "/api/auth/register",
        json={"username": "profile_user_update", "password": "password123", "role": "cashier"},
    )
    login = await client.post(
        "/api/auth/login",
        json={"username": "profile_user_update", "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    upd = await client.put(
        "/api/auth/me",
        headers=headers,
        json={"phone_number": "1234567890", "id_number": "ID-TEST-001"},
    )
    assert upd.status_code == 200

    me = await client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    data = me.json()
    assert data.get("phone_number") == "1234567890"
    assert data.get("id_number") == "ID-TEST-001"


@pytest.mark.asyncio
async def test_cannot_register_as_admin(client):
    resp = await client.post(
        "/api/auth/register",
        json={"username": "forbidden_admin", "password": "password123", "role": "admin"},
    )
    assert resp.status_code in (403, 422)


@pytest.mark.asyncio
async def test_duplicate_registration_returns_409(client):
    payload = {
        "username": f"dup_user_conflict_{_suffix()}",
        "password": "password123",
        "role": "cashier",
    }
    first = await client.post("/api/auth/register", json=payload)
    assert first.status_code == 200

    second = await client.post("/api/auth/register", json=payload)
    assert second.status_code == 409
