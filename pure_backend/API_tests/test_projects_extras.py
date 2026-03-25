from datetime import datetime, timezone

import pytest


async def _register_and_login(client, username, role, create_admin_and_login=None):
    if role == "admin":
        assert create_admin_and_login is not None
        return await create_admin_and_login(username)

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
async def test_project_detail_update_versions_deactivate(client, create_admin_and_login):
    applicant_token = await _register_and_login(client, "proj_extra_applicant", "project_applicant")
    reviewer_token = await _register_and_login(client, "proj_extra_reviewer", "reviewer")
    admin_token = await _register_and_login(client, "proj_extra_admin", "admin", create_admin_and_login)

    app_headers = {"Authorization": f"Bearer {applicant_token}"}
    rev_headers = {"Authorization": f"Bearer {reviewer_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    create = await client.post(
        "/api/projects",
        headers=app_headers,
        json={
            "title": f"Project Extra {suffix}",
            "description": "initial description",
            "content": {"scope": "v1", "budget": 100},
        },
    )
    assert create.status_code == 201
    project_id = create.json()["id"]

    detail = await client.get(f"/api/projects/{project_id}", headers=app_headers)
    assert detail.status_code == 200
    assert detail.json()["title"] == f"Project Extra {suffix}"

    update = await client.put(
        f"/api/projects/{project_id}",
        headers=app_headers,
        json={"description": "updated description"},
    )
    assert update.status_code == 200

    submit = await client.post(
        f"/api/projects/{project_id}/submit",
        headers=app_headers,
        json={"content": {"scope": "v2", "budget": 150}},
    )
    assert submit.status_code == 200

    review = await client.post(
        f"/api/projects/{project_id}/review",
        headers=rev_headers,
        json={"decision": "approve", "comment": "looks good"},
    )
    assert review.status_code == 200

    versions = await client.get(f"/api/projects/{project_id}/versions", headers=app_headers)
    assert versions.status_code == 200
    assert "items" in versions.json()
    assert len(versions.json()["items"]) >= 1

    deactivate = await client.post(f"/api/projects/{project_id}/deactivate", headers=admin_headers)
    assert deactivate.status_code == 200

    final_detail = await client.get(f"/api/projects/{project_id}", headers=admin_headers)
    assert final_detail.status_code == 200
    assert final_detail.json()["status"] == "deactivated"


@pytest.mark.asyncio
async def test_project_list_by_applicant(client):
    applicant_token = await _register_and_login(client, "proj_extra_applicant_list", "project_applicant")
    app_headers = {"Authorization": f"Bearer {applicant_token}"}

    listing = await client.get("/api/projects", headers=app_headers)
    assert listing.status_code == 200
    assert "items" in listing.json()
