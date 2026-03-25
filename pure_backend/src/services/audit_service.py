from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.audit import AccessLog, AuditLog


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def log_access(
        self,
        user_id: int | None,
        field_name: str,
        resource_type: str,
        resource_id: int | None,
    ) -> AccessLog:
        entry = AccessLog(
            user_id=user_id,
            field_name=field_name,
            resource_type=resource_type,
            resource_id=resource_id,
            accessed_at=datetime.now(timezone.utc),
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def log_action(
        self,
        user_id: int | None,
        action: str,
        resource_type: str,
        resource_id: int | None,
        ip_address: str | None = None,
        before_snapshot: dict[str, Any] | None = None,
        after_snapshot: dict[str, Any] | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
            created_at=datetime.now(timezone.utc),
        )
        self.session.add(entry)
        await self.session.flush()
        return entry
