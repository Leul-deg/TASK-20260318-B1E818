import pytest


@pytest.mark.asyncio
async def test_notifications_list_unread_read_and_read_all(client):
    await client.post("/api/auth/register", json={"username": "notif_app", "password": "password123", "role": "project_applicant"})
    login = await client.post("/api/auth/login", json={"username": "notif_app", "password": "password123"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    listing = await client.get("/api/notifications", headers=headers)
    assert listing.status_code == 200
    assert "items" in listing.json()

    unread = await client.get("/api/notifications/unread-count", headers=headers)
    assert unread.status_code == 200
    assert "unread_count" in unread.json()

    # if no notification exists, mark-read should return 404 for non-existent ID
    mark = await client.post("/api/notifications/999999/read", headers=headers)
    assert mark.status_code == 404

    read_all = await client.post("/api/notifications/read-all", headers=headers)
    assert read_all.status_code == 200
    assert "updated" in read_all.json()
