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


@pytest.mark.asyncio
async def test_after_sales_list_and_detail(client):
    token = await _register_and_login(client, "as_read_manager", "store_manager")
    headers = {"Authorization": f"Bearer {token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    create_product = await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"ASR-BC-{suffix}",
            "pinyin_code": "asread",
            "internal_code": f"ASR-SKU-{suffix}",
            "name": "AfterSales Read Product",
            "price": "20.00",
            "category": "Testing",
            "stock": 10,
            "status": "active",
        },
    )
    assert create_product.status_code == 201
    product_id = create_product.json()["id"]

    add_cart = await client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product_id, "quantity": 2},
    )
    assert add_cart.status_code == 200

    order = await client.post("/api/orders", headers=headers, json={})
    assert order.status_code == 201
    order_id = order.json()["id"]

    pay = await client.post(
        f"/api/orders/{order_id}/payments",
        headers=headers,
        json={"method": "cash", "amount": order.json()["grand_total"], "reference_number": "ASR-PAY"},
    )
    assert pay.status_code == 201

    order_detail = await client.get(f"/api/orders/{order_id}", headers=headers)
    assert order_detail.status_code == 200
    line_id = order_detail.json()["lines"][0]["id"]

    idem_key = f"as-read-idem-{suffix}"
    create_after_sales = await client.post(
        "/api/after-sales",
        headers={**headers, "idempotency_key": idem_key},
        json={
            "original_order_id": order_id,
            "type": "return",
            "reason": "defective",
            "lines": [{"original_order_line_id": line_id, "quantity": 1}],
        },
    )
    assert create_after_sales.status_code == 201
    as_id = create_after_sales.json()["id"]

    listing = await client.get("/api/after-sales", headers=headers)
    assert listing.status_code == 200
    assert "items" in listing.json()
    assert any(item["id"] == as_id for item in listing.json()["items"])

    single = await client.get(f"/api/after-sales/{as_id}", headers=headers)
    assert single.status_code == 200
    payload = single.json()
    assert payload["type"] == "return"
    assert payload["reason"] == "defective"
