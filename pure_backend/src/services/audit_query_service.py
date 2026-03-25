from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User, UserRole
from src.repositories.audit_repository import AuditRepository


class AuditQueryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = AuditRepository(session)

    async def list_audit_logs(
        self,
        current_user: User,
        offset: int,
        limit: int,
        resource_type: str | None,
        action: str | None,
        user_id: int | None,
        start_date: datetime | None,
        end_date: datetime | None,
    ):
        self._require_admin(current_user)
        return await self.repository.list_audit_logs(
            offset,
            limit,
            resource_type,
            action,
            user_id,
            start_date,
            end_date,
        )

    async def get_audit_log(self, audit_id: int, current_user: User):
        self._require_admin(current_user)
        item = await self.repository.get_by_id(audit_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit log not found")
        return item

    def _require_admin(self, current_user: User) -> None:
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
