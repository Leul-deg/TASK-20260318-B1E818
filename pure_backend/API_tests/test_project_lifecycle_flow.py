from datetime import datetime, timezone

import pytest


async def _token(client, username, role):
    await client.post("/api/auth/register", json={"username": username, "password": "password123", "role": role})
    out = await client.post("/api/auth/login", json={"username": username, "password": "password123"})
    return out.json()["access_token"]


@pytest.mark.asyncio
async def test_project_lifecycle_create_submit_review(client):
    applicant_token = await _token(client, "proj_applicant", "project_applicant")
    reviewer_token = await _token(client, "proj_reviewer", "reviewer")
    app_headers = {"Authorization": f"Bearer {applicant_token}"}
    rev_headers = {"Authorization": f"Bearer {reviewer_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    create = await client.post(
        "/api/projects",
        headers=app_headers,
        json={"title": f"Proj {suffix}", "description": "d", "content": {"k": 1}},
    )
    assert create.status_code == 201
    project_id = create.json()["id"]

    submit = await client.post(
        f"/api/projects/{project_id}/submit",
        headers=app_headers,
        json={"content": {"k": 2, "new": True}},
    )
    assert submit.status_code == 200
    assert submit.json()["status"] == "under_review"

    review = await client.post(
        f"/api/projects/{project_id}/review",
        headers=rev_headers,
        json={"decision": "reject", "comment": "Need updates"},
    )
    assert review.status_code == 200
    assert review.json()["status"] == "rejected"

    resubmit = await client.post(
        f"/api/projects/{project_id}/submit",
        headers=app_headers,
        json={"content": {"k": 3}},
    )
    assert resubmit.status_code == 200


@pytest.mark.asyncio
async def test_project_approve_flow(client):
    applicant_token = await _token(client, "proj_applicant_appr", "project_applicant")
    reviewer_token = await _token(client, "proj_reviewer_appr", "reviewer")
    app_headers = {"Authorization": f"Bearer {applicant_token}"}
    rev_headers = {"Authorization": f"Bearer {reviewer_token}"}

    suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    create = await client.post("/api/projects", headers=app_headers, json={"title": f"ProjA {suffix}", "description": "d", "content": {"k": 1}})
    assert create.status_code == 201
    pid = create.json()["id"]

    submit = await client.post(f"/api/projects/{pid}/submit", headers=app_headers, json={"content": {"k": 2}})
    assert submit.status_code == 200
    review = await client.post(f"/api/projects/{pid}/review", headers=rev_headers, json={"decision": "approve", "comment": "ok"})
    assert review.status_code == 200
    assert review.json()["status"] == "approved"
