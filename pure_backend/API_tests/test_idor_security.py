from datetime import datetime, timezone

import pytest

from src.models.notification import Notification, NotificationEventType


PASSWORD = "password123"


def _suffix() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")


async def _register_and_login(client, username: str, role: str) -> tuple[int, str]:
    register = await client.post(
        "/api/auth/register",
        json={"username": username, "password": PASSWORD, "role": role},
    )
    assert register.status_code == 200
    user_id = register.json()["id"]

    login = await client.post(
        "/api/auth/login",
        json={"username": username, "password": PASSWORD},
    )
    assert login.status_code == 200
    return user_id, login.json()["access_token"]


async def _create_product(client, headers: dict, seed: str) -> dict:
    create = await client.post(
        "/api/products",
        headers=headers,
        json={
            "barcode": f"IDOR-BC-{seed}",
            "pinyin_code": "idor",
            "internal_code": f"IDOR-SKU-{seed}",
            "name": f"IDOR Product {seed}",
            "price": "10.00",
            "category": "Security",
            "stock": 10,
            "status": "active",
        },
    )
    assert create.status_code == 201
    return create.json()


async def _create_product_for_cashier_flow(client, seed: str) -> dict:
    _, manager_token = await _register_and_login(client, f"idor_mgr_{seed}", "store_manager")
    manager_headers = {"Authorization": f"Bearer {manager_token}"}
    return await _create_product(client, manager_headers, seed)


async def _create_order_with_one_item(client, headers: dict, product_id: int) -> dict:
    add_item = await client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product_id, "quantity": 1},
    )
    assert add_item.status_code == 200

    create_order = await client.post("/api/orders", headers=headers, json={})
    assert create_order.status_code == 201
    return create_order.json()


async def _settle_order(client, headers: dict, order_id: int, amount: str) -> None:
    pay = await client.post(
        f"/api/orders/{order_id}/payments",
        headers=headers,
        json={"method": "cash", "amount": amount, "reference_number": f"IDOR-PAY-{_suffix()}"},
    )
    assert pay.status_code == 201


@pytest.mark.asyncio
async def test_user_cannot_see_other_users_orders(client):
    suffix = _suffix()
    user_a = f"idor_cashier_a_{suffix}"
    user_b = f"idor_cashier_b_{suffix}"

    _, token_a = await _register_and_login(client, user_a, "cashier")
    _, token_b = await _register_and_login(client, user_b, "cashier")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    product = await _create_product_for_cashier_flow(client, f"order-{suffix}")
    order = await _create_order_with_one_item(client, headers_a, product["id"])

    read_as_b = await client.get(f"/api/orders/{order['id']}", headers=headers_b)
    assert read_as_b.status_code in (403, 404)


@pytest.mark.asyncio
async def test_user_cannot_void_other_users_order(client):
    suffix = _suffix()
    user_a = f"idor_cashier_a_void_{suffix}"
    user_b = f"idor_cashier_b_void_{suffix}"

    _, token_a = await _register_and_login(client, user_a, "cashier")
    _, token_b = await _register_and_login(client, user_b, "cashier")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    product = await _create_product_for_cashier_flow(client, f"void-{suffix}")
    order = await _create_order_with_one_item(client, headers_a, product["id"])

    void_as_b = await client.post(f"/api/orders/{order['id']}/void", headers=headers_b)
    assert void_as_b.status_code in (403, 404)


@pytest.mark.asyncio
async def test_user_cannot_see_other_users_after_sales(client):
    suffix = _suffix()
    user_a = f"idor_cashier_a_as_{suffix}"
    user_b = f"idor_cashier_b_as_{suffix}"

    _, token_a = await _register_and_login(client, user_a, "cashier")
    _, token_b = await _register_and_login(client, user_b, "cashier")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    product = await _create_product_for_cashier_flow(client, f"as-{suffix}")
    order = await _create_order_with_one_item(client, headers_a, product["id"])
    await _settle_order(client, headers_a, order["id"], str(order["grand_total"]))

    detail = await client.get(f"/api/orders/{order['id']}", headers=headers_a)
    assert detail.status_code == 200
    line_id = detail.json()["lines"][0]["id"]

    create_after_sales = await client.post(
        "/api/after-sales",
        headers={**headers_a, "idempotency_key": f"idor-after-sales-{suffix}"},
        json={
            "original_order_id": order["id"],
            "type": "return",
            "reason": "Security test",
            "lines": [{"original_order_line_id": line_id, "quantity": 1}],
        },
    )
    assert create_after_sales.status_code == 201
    request_id = create_after_sales.json()["id"]

    read_as_b = await client.get(f"/api/after-sales/{request_id}", headers=headers_b)
    assert read_as_b.status_code in (403, 404)


@pytest.mark.asyncio
async def test_user_cannot_read_other_users_notifications(client, test_session_factory):
    suffix = _suffix()
    user_a = f"idor_reviewer_a_{suffix}"
    user_b = f"idor_reviewer_b_{suffix}"

    _, token_a = await _register_and_login(client, user_a, "reviewer")
    user_b_id, token_b = await _register_and_login(client, user_b, "reviewer")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    async with test_session_factory() as session:
        note = Notification(
            recipient_id=user_b_id,
            event_type=NotificationEventType.pending_approval,
            title="IDOR notification",
            message="notification ownership check",
            related_object_type="project",
            related_object_id=1,
            is_delivered=True,
            is_read=False,
            delivered_at=datetime.now(timezone.utc),
        )
        session.add(note)
        await session.commit()
        await session.refresh(note)
        notification_id = note.id

    own_read = await client.post(f"/api/notifications/{notification_id}/read", headers=headers_b)
    assert own_read.status_code == 200

    async with test_session_factory() as session:
        note = Notification(
            recipient_id=user_b_id,
            event_type=NotificationEventType.pending_approval,
            title="IDOR notification 2",
            message="notification ownership check",
            related_object_type="project",
            related_object_id=2,
            is_delivered=True,
            is_read=False,
            delivered_at=datetime.now(timezone.utc),
        )
        session.add(note)
        await session.commit()
        await session.refresh(note)
        foreign_notification_id = note.id

    read_as_a = await client.post(f"/api/notifications/{foreign_notification_id}/read", headers=headers_a)
    assert read_as_a.status_code in (403, 404)


@pytest.mark.asyncio
async def test_applicant_cannot_edit_other_applicants_project(client):
    suffix = _suffix()
    applicant_a = f"idor_applicant_a_{suffix}"
    applicant_b = f"idor_applicant_b_{suffix}"

    _, token_a = await _register_and_login(client, applicant_a, "project_applicant")
    _, token_b = await _register_and_login(client, applicant_b, "project_applicant")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    create_project = await client.post(
        "/api/projects",
        headers=headers_a,
        json={
            "title": f"IDOR Applicant Project {suffix}",
            "description": "owned by applicant a",
            "content": {"section": "initial"},
        },
    )
    assert create_project.status_code == 201
    project_id = create_project.json()["id"]

    update_as_b = await client.put(
        f"/api/projects/{project_id}",
        headers=headers_b,
        json={"description": "attempted unauthorized edit"},
    )
    assert update_as_b.status_code in (403, 404)
