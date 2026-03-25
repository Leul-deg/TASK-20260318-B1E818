from datetime import datetime, timezone

import pytest


async def _login(client, username, password):
    out = await client.post("/api/auth/login", json={"username": username, "password": password})
    return out.json()["access_token"]


@pytest.mark.asyncio
async def test_after_sales_create_approve_complete(client):
    await client.post("/api/auth/register", json={"username": "as_admin", "password": "password123", "role": "admin"})
    await client.post(
        "/api/auth/register",
        json={"username": "as_manager", "password": "password123", "role": "store_manager"},
    )
    admin_token = await _login(client, "as_admin", "password123")
    manager_token = await _login(client, "as_manager", "password123")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    manager_headers = {"Authorization": f"Bearer {manager_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    await client.post(
        "/api/products",
        headers=admin_headers,
        json={
            "barcode": f"AS-{suffix}",
            "pinyin_code": "as",
            "internal_code": f"AS-SKU-{suffix}",
            "name": "AS Item",
            "price": "15.00",
            "category": "Test",
            "stock": 10,
            "status": "active",
        },
    )
    product_id = (await client.get("/api/products", headers=admin_headers)).json()["items"][0]["id"]
    await client.post("/api/cart/items", headers=admin_headers, json={"product_id": product_id, "quantity": 2})
    order = await client.post("/api/orders", headers=admin_headers, json={})
    order_id = order.json()["id"]

    await client.post(
        f"/api/orders/{order_id}/payments",
        headers=admin_headers,
        json={"method": "cash", "amount": order.json()["grand_total"], "reference_number": "AS-PAY"},
    )
    line_id = (await client.get(f"/api/orders/{order_id}", headers=admin_headers)).json()["lines"][0]["id"]

    create = await client.post(
        "/api/after-sales",
        headers={**admin_headers, "idempotency_key": "as-idem-1"},
        json={
            "original_order_id": order_id,
            "type": "return",
            "reason": "Damaged",
            "lines": [{"original_order_line_id": line_id, "quantity": 1}],
        },
    )
    assert create.status_code == 201
    as_id = create.json()["id"]

    approve = await client.post(f"/api/after-sales/{as_id}/approve", headers=manager_headers)
    assert approve.status_code == 200
    complete = await client.post(f"/api/after-sales/{as_id}/complete", headers=manager_headers)
    assert complete.status_code == 200


@pytest.mark.asyncio
async def test_after_sales_reject_flow(client):
    await client.post("/api/auth/register", json={"username": "as_admin2", "password": "password123", "role": "admin"})
    await client.post("/api/auth/register", json={"username": "as_manager2", "password": "password123", "role": "store_manager"})
    admin_token = await _login(client, "as_admin2", "password123")
    manager_token = await _login(client, "as_manager2", "password123")
    ah = {"Authorization": f"Bearer {admin_token}"}
    mh = {"Authorization": f"Bearer {manager_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    await client.post("/api/products", headers=ah, json={"barcode":f"ASR-{suffix}","pinyin_code":"asr","internal_code":f"ASR-SKU-{suffix}","name":"ASR","price":"10.00","category":"T","stock":10,"status":"active"})
    pid = (await client.get("/api/products", headers=ah)).json()["items"][0]["id"]
    await client.post("/api/cart/items", headers=ah, json={"product_id": pid, "quantity": 1})
    order = await client.post("/api/orders", headers=ah, json={})
    oid = order.json()["id"]
    await client.post(f"/api/orders/{oid}/payments", headers=ah, json={"method":"cash","amount":order.json()["grand_total"]})
    line_id = (await client.get(f"/api/orders/{oid}", headers=ah)).json()["lines"][0]["id"]

    create = await client.post("/api/after-sales", headers={**ah, "idempotency_key":"rej-idem-1"}, json={"original_order_id":oid,"type":"exchange","reason":"x","lines":[{"original_order_line_id":line_id,"quantity":1}]})
    assert create.status_code == 201
    as_id = create.json()["id"]
    rej = await client.post(f"/api/after-sales/{as_id}/reject", headers=mh, json={"reason":"invalid"})
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"


@pytest.mark.asyncio
async def test_after_sales_idempotency(client):
    await client.post("/api/auth/register", json={"username": "as_admin3", "password": "password123", "role": "admin"})
    token = await _login(client, "as_admin3", "password123")
    h = {"Authorization": f"Bearer {token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    await client.post("/api/products", headers=h, json={"barcode":f"ASI-{suffix}","pinyin_code":"asi","internal_code":f"ASI-SKU-{suffix}","name":"ASI","price":"11.00","category":"T","stock":10,"status":"active"})
    pid = (await client.get("/api/products", headers=h)).json()["items"][0]["id"]
    await client.post("/api/cart/items", headers=h, json={"product_id": pid, "quantity": 1})
    order = await client.post("/api/orders", headers=h, json={})
    oid = order.json()["id"]
    await client.post(f"/api/orders/{oid}/payments", headers=h, json={"method":"cash","amount":order.json()["grand_total"]})
    line_id = (await client.get(f"/api/orders/{oid}", headers=h)).json()["lines"][0]["id"]

    payload = {"original_order_id":oid,"type":"exchange","reason":"x","lines":[{"original_order_line_id":line_id,"quantity":1}]}
    a1 = await client.post("/api/after-sales", headers={**h, "idempotency_key":"idem-same"}, json=payload)
    a2 = await client.post("/api/after-sales", headers={**h, "idempotency_key":"idem-same"}, json=payload)
    assert a1.status_code == 201 and a2.status_code == 201
    assert a1.json()["id"] == a2.json()["id"]
