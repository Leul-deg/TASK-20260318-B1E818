from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import Notification, NotificationEventType, NotificationFrequencyLog


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_notification(self, notification: Notification) -> Notification:
        self.session.add(notification)
        await self.session.flush()
        return notification

    async def get_frequency_log(
        self,
        recipient_id: int,
        event_type: NotificationEventType,
        object_id: int,
    ) -> NotificationFrequencyLog | None:
        stmt = select(NotificationFrequencyLog).where(
            NotificationFrequencyLog.recipient_id == recipient_id,
            NotificationFrequencyLog.event_type == event_type,
            NotificationFrequencyLog.object_id == object_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_frequency_log(
        self,
        recipient_id: int,
        event_type: NotificationEventType,
        object_id: int,
        last_sent_at: datetime,
    ) -> NotificationFrequencyLog:
        log = NotificationFrequencyLog(
            recipient_id=recipient_id,
            event_type=event_type,
            object_id=object_id,
            last_sent_at=last_sent_at,
        )
        self.session.add(log)
        await self.session.flush()
        return log

    async def list_notifications(
        self,
        recipient_id: int,
        offset: int,
        limit: int,
        is_read: bool | None,
    ) -> tuple[list[Notification], int]:
        stmt = select(Notification).where(Notification.recipient_id == recipient_id)
        count_stmt = select(func.count(Notification.id)).where(Notification.recipient_id == recipient_id)

        if is_read is not None:
            stmt = stmt.where(Notification.is_read == is_read)
            count_stmt = count_stmt.where(Notification.is_read == is_read)

        stmt = stmt.order_by(Notification.id.desc()).offset(offset).limit(limit)
        items_result = await self.session.execute(stmt)
        total_result = await self.session.execute(count_stmt)
        return list(items_result.scalars().all()), int(total_result.scalar_one())

    async def count_unread(self, recipient_id: int) -> int:
        stmt = select(func.count(Notification.id)).where(
            Notification.recipient_id == recipient_id,
            Notification.is_read.is_(False),
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def get_by_id(self, notification_id: int, recipient_id: int) -> Notification | None:
        stmt = select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_id == recipient_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_all_as_read(self, recipient_id: int, read_at: datetime) -> int:
        stmt = select(Notification).where(
            Notification.recipient_id == recipient_id,
            Notification.is_read.is_(False),
        )
        result = await self.session.execute(stmt)
        items = list(result.scalars().all())
        for item in items:
            item.is_read = True
            item.read_at = read_at
        await self.session.flush()
        return len(items)
