from datetime import datetime, timezone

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
async def test_features_crud_values_verify_and_permissions(client, create_admin_and_login):
    admin_token = await _register_and_login(client, "feat_admin", "admin", create_admin_and_login)
    cashier_token = await _register_and_login(client, "feat_cashier", "cashier")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cash_headers = {"Authorization": f"Bearer {cashier_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    create = await client.post(
        "/api/features",
        headers=admin_headers,
        json={
            "name": f"daily_txn_{suffix}",
            "description": "txn count rolling",
            "calculation_type": "sliding_window",
            "parameters": {"window_days": 7, "source": "orders"},
            "ttl_seconds": 60,
        },
    )
    assert create.status_code == 201
    feature_id = create.json()["id"]

    listing = await client.get("/api/features", headers=admin_headers)
    assert listing.status_code == 200
    assert any(item["id"] == feature_id for item in listing.json()["items"])

    single = await client.get(f"/api/features/{feature_id}", headers=admin_headers)
    assert single.status_code == 200

    update = await client.put(
        f"/api/features/{feature_id}",
        headers=admin_headers,
        json={"name": f"daily_txn_updated_{suffix}", "ttl_seconds": 120},
    )
    assert update.status_code == 200
    assert update.json()["name"].startswith("daily_txn_updated")

    values = await client.get(
        f"/api/features/{feature_id}/values",
        params={"entity_type": "user", "entity_id": "1"},
        headers=admin_headers,
    )
    assert values.status_code == 200
    payload = values.json()
    assert payload["status"] in {"hot", "cold"}
    assert "needs_recalculation" in payload

    verify = await client.get(
        f"/api/features/{feature_id}/verify",
        params={"entity_type": "user", "entity_id": "1"},
        headers=admin_headers,
    )
    assert verify.status_code == 200
    v = verify.json()
    assert "stored_value" in v and "recalculated_value" in v and "consistent" in v

    non_admin_create = await client.post(
        "/api/features",
        headers=cash_headers,
        json={
            "name": f"na_{suffix}",
            "description": "x",
            "calculation_type": "frequency",
            "parameters": {"x": 1},
            "ttl_seconds": 10,
        },
    )
    assert non_admin_create.status_code == 403

    non_admin_list = await client.get("/api/features", headers=cash_headers)
    assert non_admin_list.status_code == 403

    non_admin_get = await client.get(f"/api/features/{feature_id}", headers=cash_headers)
    assert non_admin_get.status_code == 403

    non_admin_update = await client.put(f"/api/features/{feature_id}", headers=cash_headers, json={"description": "x"})
    assert non_admin_update.status_code == 403

    non_admin_delete = await client.delete(f"/api/features/{feature_id}", headers=cash_headers)
    assert non_admin_delete.status_code == 403

    dele = await client.delete(f"/api/features/{feature_id}", headers=admin_headers)
    assert dele.status_code == 204
