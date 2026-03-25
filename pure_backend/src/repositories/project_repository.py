from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.project import Attachment, Project, ProjectStatus, ProjectVersion


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_project(self, project: Project) -> Project:
        self.session.add(project)
        await self.session.flush()
        return project

    async def create_version(self, version: ProjectVersion) -> ProjectVersion:
        self.session.add(version)
        await self.session.flush()
        return version

    async def create_attachment(self, attachment: Attachment) -> Attachment:
        self.session.add(attachment)
        await self.session.flush()
        return attachment

    async def get_project_by_id(self, project_id: int) -> Project | None:
        stmt = (
            select(Project)
            .where(Project.id == project_id)
            .options(selectinload(Project.versions).selectinload(ProjectVersion.attachments))
            .execution_options(populate_existing=True)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_projects(
        self,
        offset: int,
        limit: int,
        status_filter: ProjectStatus | None,
        applicant_id: int | None,
    ) -> tuple[list[Project], int]:
        stmt = select(Project)
        count_stmt = select(func.count(Project.id))

        if status_filter is not None:
            stmt = stmt.where(Project.status == status_filter)
            count_stmt = count_stmt.where(Project.status == status_filter)
        if applicant_id is not None:
            stmt = stmt.where(Project.applicant_id == applicant_id)
            count_stmt = count_stmt.where(Project.applicant_id == applicant_id)

        stmt = (
            stmt.options(selectinload(Project.versions).selectinload(ProjectVersion.attachments))
            .execution_options(populate_existing=True)
            .order_by(Project.id.desc())
            .offset(offset)
            .limit(limit)
        )

        items_result = await self.session.execute(stmt)
        total_result = await self.session.execute(count_stmt)
        return list(items_result.scalars().all()), int(total_result.scalar_one())

    async def get_version_by_id(self, project_id: int, version_id: int) -> ProjectVersion | None:
        stmt = (
            select(ProjectVersion)
            .where(ProjectVersion.id == version_id, ProjectVersion.project_id == project_id)
            .options(selectinload(ProjectVersion.attachments))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_versions(self, project_id: int) -> list[ProjectVersion]:
        stmt = (
            select(ProjectVersion)
            .where(ProjectVersion.project_id == project_id)
            .options(selectinload(ProjectVersion.attachments))
            .order_by(ProjectVersion.version_number.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
