from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User
from src.schemas.audit import AuditLogListResponse, AuditLogResponse
from src.services.audit_query_service import AuditQueryService

router = APIRouter(prefix="/api/audit-logs", tags=["audit-logs"])


def _to_response(item) -> AuditLogResponse:
    return AuditLogResponse(
        id=item.id,
        user_id=item.user_id,
        action=item.action,
        resource_type=item.resource_type,
        resource_id=item.resource_id,
        ip_address=item.ip_address,
        before_snapshot=item.before_snapshot,
        after_snapshot=item.after_snapshot,
        created_at=item.created_at,
    )


@router.get("", response_model=AuditLogListResponse)
async def list_audit_logs(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    resource_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    user_id: int | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AuditLogListResponse:
    service = AuditQueryService(db)
    items, total = await service.list_audit_logs(
        current_user,
        offset,
        limit,
        resource_type,
        action,
        user_id,
        start_date,
        end_date,
    )
    return AuditLogListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{id}", response_model=AuditLogResponse)
async def get_audit_log(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AuditLogResponse:
    service = AuditQueryService(db)
    item = await service.get_audit_log(id, current_user)
    return _to_response(item)
