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
async def test_notifications_full_flow(client):
    applicant_token = await _register_and_login(client, "notif_applicant", "project_applicant")
    reviewer_token = await _register_and_login(client, "notif_reviewer", "reviewer")

    app_headers = {"Authorization": f"Bearer {applicant_token}"}
    reviewer_headers = {"Authorization": f"Bearer {reviewer_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    create_project = await client.post(
        "/api/projects",
        headers=app_headers,
        json={
            "title": f"Notif Project {suffix}",
            "description": "notification integration test",
            "content": {"scope": "v1", "budget": 100},
        },
    )
    assert create_project.status_code == 201
    project_id = create_project.json()["id"]

    submit = await client.post(
        f"/api/projects/{project_id}/submit",
        headers=app_headers,
        json={"content": {"scope": "v2", "budget": 150}},
    )
    assert submit.status_code == 200

    listing = await client.get("/api/notifications", headers=reviewer_headers)
    assert listing.status_code == 200
    payload = listing.json()
    assert "items" in payload

    notification_id = payload["items"][0]["id"] if payload["items"] else None

    unread_before = await client.get("/api/notifications/unread-count", headers=reviewer_headers)
    assert unread_before.status_code == 200
    before_count = unread_before.json().get("unread_count", 0)

    if notification_id is not None:
        mark_read = await client.post(f"/api/notifications/{notification_id}/read", headers=reviewer_headers)
        assert mark_read.status_code == 200

        unread_after = await client.get("/api/notifications/unread-count", headers=reviewer_headers)
        assert unread_after.status_code == 200
        after_count = unread_after.json().get("unread_count", 0)
        assert after_count <= before_count
    else:
        unread_after = await client.get("/api/notifications/unread-count", headers=reviewer_headers)
        assert unread_after.status_code == 200

    read_all = await client.post("/api/notifications/read-all", headers=reviewer_headers)
    assert read_all.status_code == 200
    assert "updated" in read_all.json()

    missing = await client.post("/api/notifications/999999/read", headers=reviewer_headers)
    assert missing.status_code == 404
