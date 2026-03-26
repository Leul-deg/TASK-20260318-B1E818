from datetime import datetime, timezone

import pytest


async def _login(client, username, password):
    resp = await client.post("/api/auth/login", json={"username": username, "password": password})
    return resp.json()["access_token"]


def _suffix() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")


@pytest.mark.asyncio
async def test_product_crud_and_search(client):
    await client.post("/api/auth/register", json={"username": "manager_api", "password": "password123", "role": "store_manager"})
    token = await _login(client, "manager_api", "password123")
    headers = {"Authorization": f"Bearer {token}"}

    create = await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": "BC-API-1",
            "pinyin_code": "apple",
            "internal_code": "SKU-API-1",
            "name": "Apple",
            "price": "10.00",
            "category": "Fruit",
            "stock": 10,
            "status": "active",
        },
    )
    assert create.status_code in (201, 409)

    listing = await client.get("/api/products", headers=headers)
    assert listing.status_code == 200

    search = await client.get("/api/products/search?q=apple", headers=headers)
    assert search.status_code == 200


@pytest.mark.asyncio
async def test_product_update(client):
    await client.post("/api/auth/register", json={"username": "manager_upd", "password": "password123", "role": "store_manager"})
    token = await _login(client, "manager_upd", "password123")
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": "BC-UPD-1",
            "pinyin_code": "upd",
            "internal_code": "SKU-UPD-1",
            "name": "Orange",
            "price": "5.00",
            "category": "Fruit",
            "stock": 10,
            "status": "active",
        },
    )
    product_id = (await client.get("/api/products", headers=headers)).json()["items"][0]["id"]
    upd = await client.put(f"/api/products/{product_id}", headers=headers, json={"name": "Orange XL", "stock": 20})
    assert upd.status_code == 200
    assert upd.json()["name"] == "Orange XL"


@pytest.mark.asyncio
async def test_product_soft_delete(client, create_admin_and_login):
    token = await create_admin_and_login("admin_del")
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": "BC-DEL-1",
            "pinyin_code": "del",
            "internal_code": "SKU-DEL-1",
            "name": "Delete Me",
            "price": "6.00",
            "category": "Fruit",
            "stock": 10,
            "status": "active",
        },
    )
    product_id = (await client.get("/api/products", headers=headers)).json()["items"][0]["id"]
    dele = await client.delete(f"/api/products/{product_id}", headers=headers)
    assert dele.status_code == 204


@pytest.mark.asyncio
async def test_search_returns_empty_for_no_match(client):
    await client.post("/api/auth/register", json={"username": "manager_nom", "password": "password123", "role": "store_manager"})
    token = await _login(client, "manager_nom", "password123")
    headers = {"Authorization": f"Bearer {token}"}
    out = await client.get("/api/products/search?q=this-does-not-exist", headers=headers)
    assert out.status_code == 200
    assert out.json() == []


@pytest.mark.asyncio
async def test_duplicate_barcode_returns_409(client):
    suffix = _suffix()
    username = f"manager_dup_barcode_{suffix}"
    await client.post(
        "/api/auth/register",
        json={"username": username, "password": "password123", "role": "store_manager"},
    )
    token = await _login(client, username, "password123")
    headers = {"Authorization": f"Bearer {token}"}

    create_one = await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"BC-DUP-409-{suffix}",
            "pinyin_code": "dup",
            "internal_code": f"SKU-DUP-409-A-{suffix}",
            "name": "Duplicate A",
            "price": "9.00",
            "category": "Test",
            "stock": 5,
            "status": "active",
        },
    )
    assert create_one.status_code == 201

    create_two = await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"BC-DUP-409-{suffix}",
            "pinyin_code": "dup2",
            "internal_code": f"SKU-DUP-409-B-{suffix}",
            "name": "Duplicate B",
            "price": "11.00",
            "category": "Test",
            "stock": 3,
            "status": "active",
        },
    )
    assert create_two.status_code == 409
