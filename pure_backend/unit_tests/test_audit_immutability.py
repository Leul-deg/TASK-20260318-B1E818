import pytest

from src.models.audit import AccessLog, AuditLog
from src.services.audit_service import AuditService


def test_audit_log_model_fields_exist():
    cols = set(AuditLog.__table__.columns.keys())
    expected = {"id", "user_id", "action", "resource_type", "resource_id", "ip_address", "before_snapshot", "after_snapshot", "created_at"}
    assert expected.issubset(cols)


def test_audit_service_has_insert_only_methods():
    methods = set(dir(AuditService))
    assert "log_action" in methods
    assert "log_access" in methods
    assert "update" not in methods
    assert "delete" not in methods


class DummySession:
    def __init__(self):
        self.items = []

    def add(self, item):
        self.items.append(item)

    async def flush(self):
        return None


@pytest.mark.asyncio
async def test_log_action_creates_valid_audit_entry():
    session = DummySession()
    service = AuditService(session)
    entry = await service.log_action(
        user_id=1,
        action="x",
        resource_type="order",
        resource_id=10,
        ip_address="127.0.0.1",
        before_snapshot={"a": 1},
        after_snapshot={"a": 2},
    )
    assert isinstance(entry, AuditLog)
    assert entry.action == "x"
    assert entry.ip_address == "127.0.0.1"


@pytest.mark.asyncio
async def test_log_access_creates_valid_access_entry():
    session = DummySession()
    service = AuditService(session)
    entry = await service.log_access(user_id=1, field_name="phone_number", resource_type="user", resource_id=2)
    assert isinstance(entry, AccessLog)
    assert entry.field_name == "phone_number"
