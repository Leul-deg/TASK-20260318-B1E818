from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User
from src.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
    NotificationUnreadCountResponse,
    ReadAllResponse,
)
from src.services.notification_service import NotificationService

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _to_response(notification) -> NotificationResponse:
    return NotificationResponse(
        id=notification.id,
        recipient_id=notification.recipient_id,
        event_type=notification.event_type,
        title=notification.title,
        message=notification.message,
        related_object_type=notification.related_object_type,
        related_object_id=notification.related_object_id,
        is_delivered=notification.is_delivered,
        is_read=notification.is_read,
        delivered_at=notification.delivered_at,
        read_at=notification.read_at,
        created_at=notification.created_at,
    )


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    is_read: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NotificationListResponse:
    service = NotificationService(db)
    items, total = await service.list_notifications(current_user, offset, limit, is_read)
    return NotificationListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/unread-count", response_model=NotificationUnreadCountResponse)
async def unread_count(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NotificationUnreadCountResponse:
    service = NotificationService(db)
    count = await service.unread_count(current_user)
    return NotificationUnreadCountResponse(unread_count=count)


@router.post("/{id}/read", response_model=NotificationResponse)
async def mark_read(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> NotificationResponse:
    service = NotificationService(db)
    item = await service.mark_read(id, current_user)
    return _to_response(item)


@router.post("/read-all", response_model=ReadAllResponse)
async def mark_read_all(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReadAllResponse:
    service = NotificationService(db)
    updated = await service.mark_all_read(current_user)
    return ReadAllResponse(updated=updated)
