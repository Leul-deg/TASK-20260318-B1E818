from datetime import date, datetime, timezone

import pytest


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


@pytest.mark.asyncio
async def test_shift_crud_and_audit(client, create_admin_and_login):
    suffix = _suffix()
    admin_username = f"shift_admin_{suffix}"
    cashier_username = f"shift_cashier_{suffix}"

    cashier_id, cashier_token = await _register_and_login(client, cashier_username, "cashier")
    admin_token = await create_admin_and_login(admin_username)

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cashier_headers = {"Authorization": f"Bearer {cashier_token}"}

    cashier_me = await client.get("/api/auth/me", headers=cashier_headers)
    assert cashier_me.status_code == 200
    cashier_id = cashier_me.json()["id"]

    today = date.today().isoformat()
    create_shift = await client.post(
        "/api/shifts",
        headers=admin_headers,
        json={
            "user_id": cashier_id,
            "shift_date": today,
            "start_time": "09:00",
            "end_time": "17:00",
        },
    )
    assert create_shift.status_code in (200, 201)
    shift_id = create_shift.json()["id"]

    shifts = await client.get("/api/shifts", headers=admin_headers)
    assert shifts.status_code == 200
    items = shifts.json()
    assert any(item["id"] == shift_id for item in items)

    checkin = await client.post(f"/api/shifts/{shift_id}/checkin", headers=admin_headers)
    assert checkin.status_code == 200
    assert checkin.json()["status"] == "checked_in"

    checkout = await client.post(f"/api/shifts/{shift_id}/checkout", headers=admin_headers)
    assert checkout.status_code == 200
    assert checkout.json()["status"] == "checked_out"

    audit_logs = await client.get("/api/audit-logs", headers=admin_headers)
    assert audit_logs.status_code == 200
    audit_items = audit_logs.json().get("items", [])
    assert any(item.get("action") == "shift_change" for item in audit_items)


@pytest.mark.asyncio
async def test_shift_cancel(client, create_admin_and_login):
    suffix = _suffix()
    admin_username = f"shift_cancel_admin_{suffix}"
    cashier_username = f"shift_cancel_cashier_{suffix}"

    cashier_id, _ = await _register_and_login(client, cashier_username, "cashier")
    admin_token = await create_admin_and_login(admin_username)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    today = date.today().isoformat()
    create_shift = await client.post(
        "/api/shifts",
        headers=admin_headers,
        json={
            "user_id": cashier_id,
            "shift_date": today,
            "start_time": "09:00",
            "end_time": "17:00",
        },
    )
    assert create_shift.status_code in (200, 201)
    shift_id = create_shift.json()["id"]

    cancel = await client.post(f"/api/shifts/{shift_id}/cancel", headers=admin_headers)
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_cashier_cannot_create_shift(client):
    suffix = _suffix()
    cashier_username = f"shift_no_create_cashier_{suffix}"

    cashier_id, cashier_token = await _register_and_login(client, cashier_username, "cashier")
    cashier_headers = {"Authorization": f"Bearer {cashier_token}"}

    today = date.today().isoformat()
    create_shift = await client.post(
        "/api/shifts",
        headers=cashier_headers,
        json={
            "user_id": cashier_id,
            "shift_date": today,
            "start_time": "09:00",
            "end_time": "17:00",
        },
    )
    assert create_shift.status_code == 403
