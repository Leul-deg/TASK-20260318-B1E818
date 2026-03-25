from datetime import datetime, timedelta, timezone

import pytest

from src.models.notification import NotificationEventType
from src.services.notification_service import NotificationService


class DummyRepo:
    def __init__(self):
        self.log = None
        self.created = 0

    async def get_frequency_log(self, recipient_id, event_type, object_id):
        return self.log

    async def create_notification(self, notification):
        self.created += 1
        return notification

    async def create_frequency_log(self, recipient_id, event_type, object_id, last_sent_at):
        self.log = type("Log", (), {"last_sent_at": last_sent_at})


class DummySession:
    async def commit(self):
        return None

    async def refresh(self, obj):
        return None


@pytest.mark.asyncio
async def test_notification_frequency_throttle_skips_within_10_min():
    service = NotificationService.__new__(NotificationService)
    service.session = DummySession()
    repo = DummyRepo()
    repo.log = type("Log", (), {"last_sent_at": datetime.now(timezone.utc) - timedelta(minutes=5)})
    service.repository = repo

    out = await service.send_notification(1, NotificationEventType.pending_approval, 99, "t", "m")
    assert out is None
    assert repo.created == 0


@pytest.mark.asyncio
async def test_notification_sent_when_outside_throttle_window():
    service = NotificationService.__new__(NotificationService)
    service.session = DummySession()
    repo = DummyRepo()
    repo.log = type("Log", (), {"last_sent_at": datetime.now(timezone.utc) - timedelta(minutes=11)})
    service.repository = repo

    out = await service.send_notification(1, NotificationEventType.pending_approval, 10, "x", "y")
    assert out is not None
    assert repo.created == 1


@pytest.mark.asyncio
async def test_frequency_log_created_on_first_send():
    service = NotificationService.__new__(NotificationService)
    service.session = DummySession()
    repo = DummyRepo()
    service.repository = repo

    out = await service.send_notification(1, NotificationEventType.pending_approval, 10, "x", "y")
    assert out is not None
    assert repo.log is not None
