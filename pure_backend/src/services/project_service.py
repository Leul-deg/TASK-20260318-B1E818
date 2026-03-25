import hashlib
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import NotificationEventType
from src.models.project import Attachment, Project, ProjectStatus, ProjectVersion
from src.models.user import User, UserRole
from src.repositories.project_repository import ProjectRepository
from src.repositories.user_repository import UserRepository
from src.services.audit_service import AuditService
from src.services.notification_service import NotificationService
from src.schemas.project import ProjectCreateRequest, ProjectReviewRequest, ProjectSubmitRequest, ProjectUpdateRequest

ALLOWED_ATTACHMENT_TYPES = {"application/pdf", "image/jpeg", "image/png"}
MAX_ATTACHMENT_SIZE = 20 * 1024 * 1024
UPLOAD_ROOT = Path("/tmp/project_attachments")


class ProjectService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = ProjectRepository(session)
        self.user_repository = UserRepository(session)
        self.audit_service = AuditService(session)
        self.notification_service = NotificationService(session)

    async def create_project(self, payload: ProjectCreateRequest, current_user: User) -> Project:
        self._require_project_access_role(current_user)
        if current_user.role != UserRole.project_applicant:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only project_applicant can create projects")

        project = Project(
            title=payload.title,
            description=payload.description,
            applicant_id=current_user.id,
            status=ProjectStatus.draft,
            current_version=1,
        )
        await self.repository.create_project(project)

        version = ProjectVersion(
            project_id=project.id,
            version_number=1,
            content=payload.content,
            diff_summary=None,
        )
        await self.repository.create_version(version)

        await self.session.commit()
        return await self.get_project(project.id, current_user)

    async def list_projects(
        self,
        current_user: User,
        offset: int,
        limit: int,
        status_filter: ProjectStatus | None,
        applicant_id: int | None,
    ) -> tuple[list[Project], int]:
        self._require_project_access_role(current_user)
        scoped_applicant = applicant_id
        if current_user.role == UserRole.project_applicant:
            scoped_applicant = current_user.id

        return await self.repository.list_projects(offset, limit, status_filter, scoped_applicant)

    async def get_project(self, project_id: int, current_user: User) -> Project:
        self._require_project_access_role(current_user)
        project = await self.repository.get_project_by_id(project_id)
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

        self._authorize_project_access(project, current_user)
        return project

    async def update_project(self, project_id: int, payload: ProjectUpdateRequest, current_user: User) -> Project:
        self._require_project_access_role(current_user)
        project = await self.get_project(project_id, current_user)
        if project.applicant_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only applicant can edit project")
        if project.status not in {ProjectStatus.draft, ProjectStatus.rejected}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Project can only be edited in draft/rejected")

        if payload.title is not None:
            project.title = payload.title
        if payload.description is not None:
            project.description = payload.description
        if payload.content is not None:
            current = self._get_current_version(project)
            current.content = payload.content

        await self.session.commit()
        return await self.get_project(project_id, current_user)

    async def submit_project(self, project_id: int, payload: ProjectSubmitRequest, current_user: User) -> Project:
        self._require_project_access_role(current_user)
        project = await self.get_project(project_id, current_user)
        if project.applicant_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only applicant can submit project")
        if project.status not in {ProjectStatus.draft, ProjectStatus.rejected}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Project cannot be submitted in current status")

        prev_version = self._get_current_version(project)
        next_version_number = prev_version.version_number + 1
        diff_summary = self._generate_diff_summary(prev_version.content, payload.content)

        new_version = ProjectVersion(
            project_id=project.id,
            version_number=next_version_number,
            content=payload.content,
            diff_summary=diff_summary,
            submitted_at=datetime.now(timezone.utc),
        )
        await self.repository.create_version(new_version)

        project.current_version = next_version_number
        before_status = project.status.value
        project.status = ProjectStatus.under_review
        await self.audit_service.log_action(
            user_id=current_user.id,
            action="project_status_change",
            resource_type="project",
            resource_id=project.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"status": before_status},
            after_snapshot={"status": project.status.value},
        )
        await self.session.commit()

        reviewers = await self.user_repository.list_by_role(UserRole.reviewer)
        for reviewer in reviewers:
            await self.notification_service.send_notification(
                recipient_id=reviewer.id,
                event_type=NotificationEventType.pending_approval,
                object_id=project.id,
                title="Project Pending Review",
                message=f"Project '{project.title}' has been submitted and awaits your review.",
                related_object_type="project",
            )

        return await self.get_project(project_id, current_user)

    async def review_project(self, project_id: int, payload: ProjectReviewRequest, current_user: User) -> Project:
        self._require_project_access_role(current_user)
        if current_user.role != UserRole.reviewer:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only reviewer can review project")

        project = await self.repository.get_project_by_id(project_id)
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
        if project.status != ProjectStatus.under_review:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Project is not under review")

        current_version = self._get_current_version(project)
        current_version.reviewed_by = current_user.id
        current_version.review_comment = payload.comment

        if payload.decision == "approve":
            project.status = ProjectStatus.approved
        else:
            project.status = ProjectStatus.rejected

        await self.audit_service.log_action(
            user_id=current_user.id,
            action="project_status_change",
            resource_type="project",
            resource_id=project.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"status": "under_review"},
            after_snapshot={"status": project.status.value},
        )
        await self.session.commit()

        await self.notification_service.send_notification(
            recipient_id=project.applicant_id,
            event_type=NotificationEventType.review_completed,
            object_id=project.id,
            title="Project Review Update",
            message=f"Your project '{project.title}' has been {project.status.value}.",
            related_object_type="project",
        )

        return await self.get_project(project_id, current_user)

    async def deactivate_project(self, project_id: int, current_user: User) -> Project:
        self._require_project_access_role(current_user)
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin can deactivate project")

        project = await self.repository.get_project_by_id(project_id)
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

        before_status = project.status.value
        project.status = ProjectStatus.deactivated
        await self.audit_service.log_action(
            user_id=current_user.id,
            action="project_status_change",
            resource_type="project",
            resource_id=project.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"status": before_status},
            after_snapshot={"status": "deactivated"},
        )
        await self.session.commit()

        await self.notification_service.send_notification(
            recipient_id=project.applicant_id,
            event_type=NotificationEventType.contract_expiration,
            object_id=project.id,
            title="Project Deactivated",
            message=f"Your project '{project.title}' has been deactivated.",
            related_object_type="project",
        )

        return await self.get_project(project_id, current_user)

    async def upload_attachment(
        self,
        project_id: int,
        version_id: int,
        file: UploadFile,
        current_user: User,
    ) -> Attachment:
        self._require_project_access_role(current_user)
        project = await self.get_project(project_id, current_user)
        if current_user.role == UserRole.project_applicant and project.applicant_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot upload to another user's project")

        version = await self.repository.get_version_by_id(project_id, version_id)
        if not version:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project version not found")

        if file.content_type not in ALLOWED_ATTACHMENT_TYPES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF/JPG/PNG files are allowed")

        data = await file.read()
        file_size = len(data)
        if file_size > MAX_ATTACHMENT_SIZE:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Attachment exceeds 20MB size limit")

        sha256 = hashlib.sha256(data).hexdigest()
        safe_name = f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}_{file.filename}"

        upload_dir = UPLOAD_ROOT / str(project_id) / str(version_id)
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / safe_name
        with file_path.open("wb") as f:
            f.write(data)

        attachment = Attachment(
            project_version_id=version.id,
            filename=file.filename or safe_name,
            file_path=str(file_path),
            file_size=file_size,
            mime_type=file.content_type or "application/octet-stream",
            sha256_fingerprint=sha256,
        )
        await self.repository.create_attachment(attachment)
        await self.session.commit()
        await self.session.refresh(attachment)
        return attachment

    async def list_versions(self, project_id: int, current_user: User) -> list[ProjectVersion]:
        self._require_project_access_role(current_user)
        _ = await self.get_project(project_id, current_user)
        return await self.repository.list_versions(project_id)

    def _get_current_version(self, project: Project) -> ProjectVersion:
        if not project.versions:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Project has no versions")

        for version in project.versions:
            if version.version_number == project.current_version:
                return version
        return max(project.versions, key=lambda item: item.version_number)

    def _generate_diff_summary(self, old_content: dict, new_content: dict) -> str:
        changes: list[str] = []

        def walk(old_value, new_value, path: str) -> None:
            if isinstance(old_value, dict) and isinstance(new_value, dict):
                old_keys = set(old_value.keys())
                new_keys = set(new_value.keys())

                for key in sorted(new_keys - old_keys):
                    key_path = f"{path}.{key}" if path else key
                    changes.append(f"{key_path}: added")
                for key in sorted(old_keys - new_keys):
                    key_path = f"{path}.{key}" if path else key
                    changes.append(f"{key_path}: removed")
                for key in sorted(old_keys & new_keys):
                    key_path = f"{path}.{key}" if path else key
                    walk(old_value[key], new_value[key], key_path)
                return

            if old_value != new_value:
                key_path = path if path else "root"
                changes.append(f"{key_path}: changed")

        walk(old_content, new_content, "")
        return "; ".join(changes) if changes else "no changes"

    def _require_project_access_role(self, current_user: User) -> None:
        allowed = {UserRole.admin, UserRole.store_manager, UserRole.reviewer, UserRole.project_applicant}
        if current_user.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role permissions")

    def _authorize_project_access(self, project: Project, current_user: User) -> None:
        if current_user.role in {UserRole.admin, UserRole.store_manager, UserRole.reviewer}:
            return
        if current_user.role == UserRole.project_applicant and project.applicant_id == current_user.id:
            return
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
