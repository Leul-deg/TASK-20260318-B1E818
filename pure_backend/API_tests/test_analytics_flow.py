from datetime import date

import pytest


async def _register_and_login(client, username, role, create_admin_and_login=None):
    if role == "admin":
        assert create_admin_and_login is not None
        return await create_admin_and_login(username)

    await client.post("/api/auth/register", json={"username": username, "password": "password123", "role": role})
    out = await client.post("/api/auth/login", json={"username": username, "password": "password123"})
    assert out.status_code == 200
    return out.json()["access_token"]


@pytest.mark.asyncio
async def test_analytics_daily_and_export_permissions(client, create_admin_and_login):
    admin_token = await _register_and_login(client, "ana_admin", "admin", create_admin_and_login)
    manager_token = await _register_and_login(client, "ana_mgr", "store_manager")
    cashier_token = await _register_and_login(client, "ana_cash", "cashier")
    ah = {"Authorization": f"Bearer {admin_token}"}
    mh = {"Authorization": f"Bearer {manager_token}"}
    ch = {"Authorization": f"Bearer {cashier_token}"}

    today = date.today().isoformat()

    daily = await client.get("/api/analytics/daily", params={"date": today}, headers=ah)
    assert daily.status_code == 200
    d = daily.json()
    for key in ["transaction_volume", "total_revenue", "conversion_rate", "active_users", "dispute_rate"]:
        assert key in d

    export = await client.get(
        "/api/analytics/export",
        params={"start_date": today, "end_date": today},
        headers=mh,
    )
    assert export.status_code == 200
    assert "text/csv" in export.headers.get("content-type", "")

    deny_daily = await client.get("/api/analytics/daily", params={"date": today}, headers=ch)
    assert deny_daily.status_code == 403

    deny_export = await client.get(
        "/api/analytics/export",
        params={"start_date": today, "end_date": today},
        headers=ch,
    )
    assert deny_export.status_code == 403
