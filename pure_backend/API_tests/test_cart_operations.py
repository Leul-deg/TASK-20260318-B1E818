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
async def test_cart_operations_full_flow(client):
    token = await _register_and_login(client, "cart_manager_user", "store_manager")
    headers = {"Authorization": f"Bearer {token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    create_product = await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"CART-BC-{suffix}",
            "pinyin_code": "cart",
            "internal_code": f"CART-SKU-{suffix}",
            "name": "Cart Test Product",
            "price": "12.50",
            "category": "Testing",
            "stock": 20,
            "status": "active",
        },
    )
    assert create_product.status_code == 201
    product_id = create_product.json()["id"]

    add_item = await client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product_id, "quantity": 1},
    )
    assert add_item.status_code in (200, 201)

    get_cart = await client.get("/api/cart", headers=headers)
    assert get_cart.status_code == 200
    cart_data = get_cart.json()
    assert len(cart_data["items"]) == 1
    assert cart_data["items"][0]["quantity"] == 1
    item_id = cart_data["items"][0]["item_id"]

    update_item = await client.put(
        f"/api/cart/items/{item_id}",
        headers=headers,
        json={"quantity": 3},
    )
    assert update_item.status_code == 200

    get_cart_after_update = await client.get("/api/cart", headers=headers)
    assert get_cart_after_update.status_code == 200
    cart_after_update = get_cart_after_update.json()
    assert len(cart_after_update["items"]) == 1
    assert cart_after_update["items"][0]["quantity"] == 3

    remove_item = await client.delete(f"/api/cart/items/{item_id}", headers=headers)
    assert remove_item.status_code in (200, 204)

    get_cart_after_remove = await client.get("/api/cart", headers=headers)
    assert get_cart_after_remove.status_code == 200
    cart_after_remove = get_cart_after_remove.json()
    assert len(cart_after_remove["items"]) == 0
    assert cart_after_remove["total_items"] == 0

    add_again = await client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product_id, "quantity": 2},
    )
    assert add_again.status_code in (200, 201)

    clear_cart = await client.delete("/api/cart", headers=headers)
    assert clear_cart.status_code in (200, 204)

    get_cart_after_clear = await client.get("/api/cart", headers=headers)
    assert get_cart_after_clear.status_code == 200
    cart_after_clear = get_cart_after_clear.json()
    assert len(cart_after_clear["items"]) == 0
    assert cart_after_clear["total_items"] == 0
