from datetime import datetime

from pydantic import BaseModel

from src.models.notification import NotificationEventType


class NotificationResponse(BaseModel):
    id: int
    recipient_id: int
    event_type: NotificationEventType
    title: str
    message: str
    related_object_type: str
    related_object_id: int
    is_delivered: bool
    is_read: bool
    delivered_at: datetime | None
    read_at: datetime | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    offset: int
    limit: int


class NotificationUnreadCountResponse(BaseModel):
    unread_count: int


class ReadAllResponse(BaseModel):
    updated: int
