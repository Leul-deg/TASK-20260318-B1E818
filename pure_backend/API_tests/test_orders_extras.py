from datetime import datetime, timezone

import pytest


async def _register_and_login(client, username, role):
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


async def _create_product(client, headers, suffix, stock=10, price="10.00", name="Order Extra Product"):
    create = await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"ORDX-BC-{suffix}",
            "pinyin_code": "ordx",
            "internal_code": f"ORDX-SKU-{suffix}",
            "name": name,
            "price": price,
            "category": "Testing",
            "stock": stock,
            "status": "active",
        },
    )
    assert create.status_code == 201
    return create.json()


@pytest.mark.asyncio
async def test_order_list_authorized(client):
    token = await _register_and_login(client, "orders_list_mgr", "store_manager")
    headers = {"Authorization": f"Bearer {token}"}
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

    product = await _create_product(client, headers, suffix)
    add = await client.post("/api/cart/items", headers=headers, json={"product_id": product["id"], "quantity": 1})
    assert add.status_code == 200

    create_order = await client.post("/api/orders", headers=headers, json={})
    assert create_order.status_code == 201

    listing = await client.get("/api/orders", headers=headers)
    assert listing.status_code == 200
    assert "items" in listing.json()


@pytest.mark.asyncio
async def test_order_void_restores_stock(client):
    token = await _register_and_login(client, "orders_void_mgr", "store_manager")
    headers = {"Authorization": f"Bearer {token}"}
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

    product = await _create_product(client, headers, suffix, stock=10)
    product_id = product["id"]

    add = await client.post("/api/cart/items", headers=headers, json={"product_id": product_id, "quantity": 2})
    assert add.status_code == 200

    order = await client.post("/api/orders", headers=headers, json={})
    assert order.status_code == 201
    order_id = order.json()["id"]

    void = await client.post(f"/api/orders/{order_id}/void", headers=headers)
    assert void.status_code == 200
    assert void.json()["status"] == "voided"

    product_after = await client.get(f"/api/products/{product_id}?include_inactive=true", headers=headers)
    assert product_after.status_code == 200
    assert product_after.json()["stock"] == 10


@pytest.mark.asyncio
async def test_order_receipt(client):
    token = await _register_and_login(client, "orders_receipt_mgr", "store_manager")
    headers = {"Authorization": f"Bearer {token}"}
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

    product = await _create_product(client, headers, suffix, stock=10, price="25.00")
    add = await client.post("/api/cart/items", headers=headers, json={"product_id": product["id"], "quantity": 2})
    assert add.status_code == 200

    order = await client.post("/api/orders", headers=headers, json={})
    assert order.status_code == 201
    order_id = order.json()["id"]

    pay = await client.post(
        f"/api/orders/{order_id}/payments",
        headers=headers,
        json={"method": "cash", "amount": order.json()["grand_total"], "reference_number": "RCPT-1"},
    )
    assert pay.status_code == 201

    receipt = await client.get(f"/api/orders/{order_id}/receipt", headers=headers)
    assert receipt.status_code == 200
    data = receipt.json()
    for key in ["order_number", "timestamp", "store", "lines", "subtotal", "discount_total", "grand_total", "payment"]:
        assert key in data


@pytest.mark.asyncio
async def test_order_list_payments(client):
    token = await _register_and_login(client, "orders_payments_mgr", "store_manager")
    headers = {"Authorization": f"Bearer {token}"}
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

    product = await _create_product(client, headers, suffix, stock=10, price="30.00")
    await client.post("/api/cart/items", headers=headers, json={"product_id": product["id"], "quantity": 2})
    order = await client.post("/api/orders", headers=headers, json={})
    order_id = order.json()["id"]

    pay = await client.post(
        f"/api/orders/{order_id}/payments",
        headers=headers,
        json={"method": "bank_card", "amount": order.json()["grand_total"], "reference_number": "PAY-LIST-1"},
    )
    assert pay.status_code == 201

    payments = await client.get(f"/api/orders/{order_id}/payments", headers=headers)
    assert payments.status_code == 200
    payload = payments.json()
    assert "items" in payload
    assert len(payload["items"]) >= 1


@pytest.mark.asyncio
async def test_get_product_by_id(client):
    token = await _register_and_login(client, "orders_product_get_mgr", "store_manager")
    headers = {"Authorization": f"Bearer {token}"}
    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

    product = await _create_product(client, headers, suffix, name="Fetchable Product")
    product_id = product["id"]

    fetched = await client.get(f"/api/products/{product_id}", headers=headers)
    assert fetched.status_code == 200
    data = fetched.json()
    assert data["name"] == "Fetchable Product"
    assert data["barcode"] == f"ORDX-BC-{suffix}"
