import pytest


async def _register_and_login(client, username, role, create_admin_and_login=None):
    if role == "admin":
        assert create_admin_and_login is not None
        return await create_admin_and_login(username)

    await client.post("/api/auth/register", json={"username": username, "password": "password123", "role": role})
    out = await client.post("/api/auth/login", json={"username": username, "password": "password123"})
    assert out.status_code == 200
    return out.json()["access_token"]


@pytest.mark.asyncio
async def test_operation_config_crud_and_rollback_permissions(client, create_admin_and_login):
    admin_token = await _register_and_login(client, "cfg_admin", "admin", create_admin_and_login)
    cashier_token = await _register_and_login(client, "cfg_cashier", "cashier")
    ah = {"Authorization": f"Bearer {admin_token}"}
    ch = {"Authorization": f"Bearer {cashier_token}"}

    create = await client.put(
        "/api/config/test_key",
        headers=ah,
        json={"value": {"enabled": True, "threshold": 10}, "rollout_percentage": 80},
    )
    assert create.status_code == 200

    listing = await client.get("/api/config", headers=ah)
    assert listing.status_code == 200
    assert any(item["key"] == "test_key" for item in listing.json()["items"])

    single = await client.get("/api/config/test_key", headers=ah)
    assert single.status_code == 200

    update = await client.put(
        "/api/config/test_key",
        headers=ah,
        json={"value": {"enabled": False, "threshold": 5}, "rollout_percentage": 40},
    )
    assert update.status_code == 200
    assert update.json()["previous_value"] is not None

    rollback = await client.post("/api/config/test_key/rollback", headers=ah)
    assert rollback.status_code == 200
    assert rollback.json()["value"]["enabled"] is True
    assert rollback.json()["previous_value"] is None

    deny_list = await client.get("/api/config", headers=ch)
    assert deny_list.status_code == 403
    deny_get = await client.get("/api/config/test_key", headers=ch)
    assert deny_get.status_code == 403
    deny_put = await client.put("/api/config/test_key", headers=ch, json={"value": {"x": 1}, "rollout_percentage": 100})
    assert deny_put.status_code == 403
    deny_rb = await client.post("/api/config/test_key/rollback", headers=ch)
    assert deny_rb.status_code == 403
