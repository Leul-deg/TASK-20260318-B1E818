from datetime import datetime

from pydantic import BaseModel, Field

from src.models.project import ProjectStatus


class ProjectCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    content: dict


class ProjectUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    content: dict | None = None


class ProjectSubmitRequest(BaseModel):
    content: dict


class ProjectReviewRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    comment: str | None = None


class AttachmentResponse(BaseModel):
    id: int
    filename: str
    file_size: int
    mime_type: str
    sha256_fingerprint: str
    uploaded_at: datetime


class ProjectVersionResponse(BaseModel):
    id: int
    project_id: int
    version_number: int
    content: dict
    diff_summary: str | None
    submitted_at: datetime
    reviewed_by: int | None
    review_comment: str | None
    attachments: list[AttachmentResponse] = []


class ProjectResponse(BaseModel):
    id: int
    title: str
    description: str | None
    applicant_id: int
    status: ProjectStatus
    current_version: int
    created_at: datetime
    updated_at: datetime
    current_version_detail: ProjectVersionResponse | None = None


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    offset: int
    limit: int


class ProjectVersionListResponse(BaseModel):
    items: list[ProjectVersionResponse]
    total: int
