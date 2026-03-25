import pytest


@pytest.mark.asyncio
async def test_permission_checks_and_error_cases(client):
    await client.post("/api/auth/register", json={"username": "perm_cashier", "password": "password123", "role": "cashier"})
    await client.post("/api/auth/register", json={"username": "perm_admin", "password": "password123", "role": "admin"})

    cashier_login = await client.post("/api/auth/login", json={"username": "perm_cashier", "password": "password123"})
    admin_login = await client.post("/api/auth/login", json={"username": "perm_admin", "password": "password123"})
    cashier_headers = {"Authorization": f"Bearer {cashier_login.json()['access_token']}"}
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # unauthorized
    unauth = await client.get("/api/orders")
    assert unauth.status_code == 401

    # cashier cannot create product
    denied = await client.post(
        "/api/products",
        headers=cashier_headers,
        json={
            "barcode": "PERM-1",
            "pinyin_code": "perm",
            "internal_code": "PERM-SKU-1",
            "name": "P",
            "price": "1.00",
            "category": "C",
            "stock": 1,
            "status": "active",
        },
    )
    assert denied.status_code == 403

    # not found
    not_found = await client.get("/api/orders/999999", headers=admin_headers)
    assert not_found.status_code == 404

    # invalid input
    invalid = await client.post("/api/auth/register", json={"username": "x", "password": "1", "role": "cashier"})
    assert invalid.status_code in (400, 422)


@pytest.mark.asyncio
async def test_cashier_cannot_access_projects(client):
    await client.post("/api/auth/register", json={"username": "cash_proj", "password": "password123", "role": "cashier"})
    login = await client.post("/api/auth/login", json={"username": "cash_proj", "password": "password123"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    out = await client.get("/api/projects", headers=headers)
    assert out.status_code == 403


@pytest.mark.asyncio
async def test_applicant_cannot_approve_project(client):
    await client.post("/api/auth/register", json={"username": "app_no_review", "password": "password123", "role": "project_applicant"})
    await client.post("/api/auth/register", json={"username": "review_ok", "password": "password123", "role": "reviewer"})
    app_login = await client.post("/api/auth/login", json={"username": "app_no_review", "password": "password123"})
    rev_login = await client.post("/api/auth/login", json={"username": "review_ok", "password": "password123"})
    app_headers = {"Authorization": f"Bearer {app_login.json()['access_token']}"}
    rev_headers = {"Authorization": f"Bearer {rev_login.json()['access_token']}"}

    create = await client.post("/api/projects", headers=app_headers, json={"title": "P1", "description": "d", "content": {"a": 1}})
    pid = create.json()["id"]
    await client.post(f"/api/projects/{pid}/submit", headers=app_headers, json={"content": {"a": 2}})

    deny = await client.post(f"/api/projects/{pid}/review", headers=app_headers, json={"decision": "approve", "comment": "x"})
    assert deny.status_code == 403

    ok = await client.post(f"/api/projects/{pid}/review", headers=rev_headers, json={"decision": "approve", "comment": "ok"})
    assert ok.status_code == 200


@pytest.mark.asyncio
async def test_non_admin_cannot_access_audit_logs(client):
    await client.post("/api/auth/register", json={"username": "audit_non_admin", "password": "password123", "role": "cashier"})
    login = await client.post("/api/auth/login", json={"username": "audit_non_admin", "password": "password123"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    list_out = await client.get("/api/audit-logs", headers=headers)
    assert list_out.status_code == 403

    one_out = await client.get("/api/audit-logs/1", headers=headers)
    assert one_out.status_code == 403
