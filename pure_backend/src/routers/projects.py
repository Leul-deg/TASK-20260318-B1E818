from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.project import ProjectStatus
from src.models.user import User
from src.schemas.project import (
    AttachmentResponse,
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectReviewRequest,
    ProjectSubmitRequest,
    ProjectUpdateRequest,
    ProjectVersionListResponse,
    ProjectVersionResponse,
)
from src.services.project_service import ProjectService

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _attachment_to_response(attachment) -> AttachmentResponse:
    return AttachmentResponse(
        id=attachment.id,
        filename=attachment.filename,
        file_size=attachment.file_size,
        mime_type=attachment.mime_type,
        sha256_fingerprint=attachment.sha256_fingerprint,
        uploaded_at=attachment.uploaded_at,
    )


def _version_to_response(version) -> ProjectVersionResponse:
    return ProjectVersionResponse(
        id=version.id,
        project_id=version.project_id,
        version_number=version.version_number,
        content=version.content,
        diff_summary=version.diff_summary,
        submitted_at=version.submitted_at,
        reviewed_by=version.reviewed_by,
        review_comment=version.review_comment,
        attachments=[_attachment_to_response(item) for item in version.attachments],
    )


def _project_to_response(project) -> ProjectResponse:
    current_version = None
    for version in project.versions:
        if version.version_number == project.current_version:
            current_version = version
            break
    if current_version is None and project.versions:
        current_version = max(project.versions, key=lambda item: item.version_number)

    return ProjectResponse(
        id=project.id,
        title=project.title,
        description=project.description,
        applicant_id=project.applicant_id,
        status=project.status,
        current_version=project.current_version,
        created_at=project.created_at,
        updated_at=project.updated_at,
        current_version_detail=_version_to_response(current_version) if current_version else None,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    service = ProjectService(db)
    project = await service.create_project(payload, current_user)
    return _project_to_response(project)


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: ProjectStatus | None = Query(default=None, alias="status"),
    applicant: int | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectListResponse:
    service = ProjectService(db)
    projects, total = await service.list_projects(current_user, offset, limit, status_filter, applicant)
    return ProjectListResponse(
        items=[_project_to_response(project) for project in projects],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{id}", response_model=ProjectResponse)
async def get_project(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    service = ProjectService(db)
    project = await service.get_project(id, current_user)
    return _project_to_response(project)


@router.put("/{id}", response_model=ProjectResponse)
async def update_project(
    id: int,
    payload: ProjectUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    service = ProjectService(db)
    project = await service.update_project(id, payload, current_user)
    return _project_to_response(project)


@router.post("/{id}/submit", response_model=ProjectResponse)
async def submit_project(
    id: int,
    payload: ProjectSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    service = ProjectService(db)
    project = await service.submit_project(id, payload, current_user)
    return _project_to_response(project)


@router.post("/{id}/review", response_model=ProjectResponse)
async def review_project(
    id: int,
    payload: ProjectReviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    service = ProjectService(db)
    project = await service.review_project(id, payload, current_user)
    return _project_to_response(project)


@router.post("/{id}/deactivate", response_model=ProjectResponse)
async def deactivate_project(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    service = ProjectService(db)
    project = await service.deactivate_project(id, current_user)
    return _project_to_response(project)


@router.post("/{id}/versions/{version_id}/attachments", response_model=AttachmentResponse)
async def upload_attachment(
    id: int,
    version_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttachmentResponse:
    service = ProjectService(db)
    attachment = await service.upload_attachment(id, version_id, file, current_user)
    return _attachment_to_response(attachment)


@router.get("/{id}/versions", response_model=ProjectVersionListResponse)
async def list_versions(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectVersionListResponse:
    service = ProjectService(db)
    versions = await service.list_versions(id, current_user)
    return ProjectVersionListResponse(
        items=[_version_to_response(version) for version in versions],
        total=len(versions),
    )
