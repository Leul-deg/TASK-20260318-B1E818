from datetime import datetime, timezone

import pytest


async def _register_and_login(client, username, role, create_admin_and_login=None):
    if role == "admin":
        assert create_admin_and_login is not None
        return await create_admin_and_login(username)

    await client.post(
        "/api/auth/register",
        json={"username": username, "password": "password123", "role": role},
    )
    login = await client.post(
        "/api/auth/login",
        json={"username": username, "password": "password123"},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


@pytest.mark.asyncio
async def test_promotions_crud_and_permissions(client, create_admin_and_login):
    admin_token = await _register_and_login(client, "promo_admin_user", "admin", create_admin_and_login)
    cashier_token = await _register_and_login(client, "promo_cashier_user", "cashier")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cashier_headers = {"Authorization": f"Bearer {cashier_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    payload = {
        "name": f"Save30-{suffix}",
        "type": "spend_and_save",
        "conditions": {"min_spend": 200},
        "discount_value": 30,
        "is_active": True,
        "priority": 1,
        "start_date": "2025-01-01T00:00:00",
        "end_date": "2027-12-31T23:59:59",
    }

    create = await client.post("/api/promotions", headers=admin_headers, json=payload)
    assert create.status_code == 201
    promo_id = create.json()["id"]

    listing = await client.get("/api/promotions", headers=admin_headers)
    assert listing.status_code == 200
    assert any(item["id"] == promo_id for item in listing.json()["items"])

    single = await client.get(f"/api/promotions/{promo_id}", headers=admin_headers)
    assert single.status_code == 200
    assert single.json()["name"] == payload["name"]

    update = await client.put(
        f"/api/promotions/{promo_id}",
        headers=admin_headers,
        json={"discount_value": 50},
    )
    assert update.status_code == 200
    assert str(update.json()["discount_value"]).startswith("50")

    delete = await client.delete(f"/api/promotions/{promo_id}", headers=admin_headers)
    assert delete.status_code in (200, 204)

    non_admin_create = await client.post("/api/promotions", headers=cashier_headers, json=payload)
    assert non_admin_create.status_code == 403

    non_admin_list = await client.get("/api/promotions", headers=cashier_headers)
    assert non_admin_list.status_code in (200, 403)
