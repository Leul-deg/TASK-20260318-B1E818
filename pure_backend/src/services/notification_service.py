from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import Notification, NotificationEventType
from src.models.user import User
from src.repositories.notification_repository import NotificationRepository


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = NotificationRepository(session)

    async def send_notification(
        self,
        recipient_id: int,
        event_type: NotificationEventType,
        object_id: int,
        title: str,
        message: str,
        related_object_type: str = "project",
    ) -> Notification | None:
        now = datetime.now(timezone.utc)

        frequency_log = await self.repository.get_frequency_log(recipient_id, event_type, object_id)
        if frequency_log:
            last_sent_at = frequency_log.last_sent_at
            if last_sent_at.tzinfo is None:
                last_sent_at = last_sent_at.replace(tzinfo=timezone.utc)

            if last_sent_at >= now - timedelta(minutes=10):
                return None

        notification = Notification(
            recipient_id=recipient_id,
            event_type=event_type,
            title=title,
            message=message,
            related_object_type=related_object_type,
            related_object_id=object_id,
            is_delivered=True,
            is_read=False,
            delivered_at=now,
        )
        await self.repository.create_notification(notification)

        if frequency_log:
            frequency_log.last_sent_at = now
        else:
            await self.repository.create_frequency_log(recipient_id, event_type, object_id, now)

        await self.session.commit()
        await self.session.refresh(notification)
        return notification

    async def list_notifications(
        self,
        current_user: User,
        offset: int,
        limit: int,
        is_read: bool | None,
    ) -> tuple[list[Notification], int]:
        return await self.repository.list_notifications(current_user.id, offset, limit, is_read)

    async def unread_count(self, current_user: User) -> int:
        return await self.repository.count_unread(current_user.id)

    async def mark_read(self, notification_id: int, current_user: User) -> Notification:
        notification = await self.repository.get_by_id(notification_id, current_user.id)
        if not notification:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

        if not notification.is_read:
            notification.is_read = True
            notification.read_at = datetime.now(timezone.utc)
            await self.session.commit()
            await self.session.refresh(notification)

        return notification

    async def mark_all_read(self, current_user: User) -> int:
        count = await self.repository.mark_all_as_read(current_user.id, datetime.now(timezone.utc))
        await self.session.commit()
        return count
