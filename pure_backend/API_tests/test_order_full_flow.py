from datetime import datetime, timezone

import pytest


async def _register_and_login(client, username, role, create_admin_and_login=None):
    if role == "admin":
        assert create_admin_and_login is not None
        return await create_admin_and_login(username)

    await client.post("/api/auth/register", json={"username": username, "password": "password123", "role": role})
    login = await client.post("/api/auth/login", json={"username": username, "password": "password123"})
    return login.json()["access_token"]


@pytest.mark.asyncio
async def test_full_order_flow_create_pay_settle(client, create_admin_and_login):
    token = await _register_and_login(client, "order_user", "admin", create_admin_and_login)
    headers = {"Authorization": f"Bearer {token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"ORD-{suffix}",
            "pinyin_code": "milk",
            "internal_code": f"ORD-SKU-{suffix}",
            "name": "Milk",
            "price": "20.00",
            "category": "Dairy",
            "stock": 5,
            "status": "active",
        },
    )

    products = (await client.get("/api/products", headers=headers)).json()["items"]
    product_id = products[0]["id"]

    add = await client.post("/api/cart/items", headers=headers, json={"product_id": product_id, "quantity": 2})
    assert add.status_code == 200

    order = await client.post("/api/orders", headers=headers, json={})
    assert order.status_code == 201
    order_id = order.json()["id"]

    payment = await client.post(
        f"/api/orders/{order_id}/payments",
        headers=headers,
        json={"method": "cash", "amount": order.json()["grand_total"], "reference_number": "PAY-1"},
    )
    assert payment.status_code == 201

    detail = await client.get(f"/api/orders/{order_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["status"] == "settled"


@pytest.mark.asyncio
async def test_split_payment_flow(client, create_admin_and_login):
    token = await _register_and_login(client, "order_split_user", "admin", create_admin_and_login)
    headers = {"Authorization": f"Bearer {token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"ORD-SP-{suffix}",
            "pinyin_code": "split",
            "internal_code": f"ORD-SP-SKU-{suffix}",
            "name": "SplitItem",
            "price": "50.00",
            "category": "Test",
            "stock": 5,
            "status": "active",
        },
    )
    product_id = (await client.get("/api/products", headers=headers)).json()["items"][0]["id"]
    await client.post("/api/cart/items", headers=headers, json={"product_id": product_id, "quantity": 2})
    order = await client.post("/api/orders", headers=headers, json={})
    order_id = order.json()["id"]

    p1 = await client.post(
        f"/api/orders/{order_id}/payments",
        headers=headers,
        json={"method": "cash", "amount": "30.00", "reference_number": "S1"},
    )
    assert p1.status_code == 201

    p2 = await client.post(
        f"/api/orders/{order_id}/payments",
        headers=headers,
        json={"method": "bank_card", "amount": "70.00", "reference_number": "S2"},
    )
    assert p2.status_code == 201

    detail = await client.get(f"/api/orders/{order_id}", headers=headers)
    assert detail.status_code == 200 and detail.json()["status"] == "settled"
