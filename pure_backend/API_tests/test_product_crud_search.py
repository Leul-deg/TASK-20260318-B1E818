import pytest


async def _login(client, username, password):
    resp = await client.post("/api/auth/login", json={"username": username, "password": password})
    return resp.json()["access_token"]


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
async def test_product_soft_delete(client):
    await client.post("/api/auth/register", json={"username": "admin_del", "password": "password123", "role": "admin"})
    token = await _login(client, "admin_del", "password123")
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
