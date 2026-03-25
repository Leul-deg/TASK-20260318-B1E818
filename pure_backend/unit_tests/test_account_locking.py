from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from src.services.auth_service import AuthService


class DummyUser:
    def __init__(self):
        self.id = 1
        self.username = "u"
        self.hashed_password = "$2b$12$invalid"
        self.failed_login_attempts = 0
        self.locked_until = None
        self.is_locked = False
        self.is_active = True


class DummyRepo:
    def __init__(self, user):
        self.user = user

    async def get_by_username(self, username):
        return self.user

    async def update_login_failure(self, user, failed_attempts, locked_until):
        user.failed_login_attempts = failed_attempts
        user.locked_until = locked_until
        user.is_locked = locked_until is not None

    async def reset_login_failures(self, user):
        user.failed_login_attempts = 0
        user.locked_until = None
        user.is_locked = False

    async def get_by_id(self, user_id):
        return self.user


class DummySession:
    async def commit(self):
        return None


class DummyAudit:
    async def log_action(self, **kwargs):
        return None


@pytest.mark.asyncio
async def test_account_locks_after_five_failed_attempts(monkeypatch):
    user = DummyUser()
    service = AuthService.__new__(AuthService)
    service.session = DummySession()
    service.user_repository = DummyRepo(user)
    service.audit_service = DummyAudit()

    monkeypatch.setattr("src.services.auth_service.verify_password", lambda p, h: False)

    for _ in range(4):
        with pytest.raises(HTTPException) as exc:
            await service.login("u", "bad")
        assert exc.value.status_code == 401

    with pytest.raises(HTTPException) as exc:
        await service.login("u", "bad")
    assert exc.value.status_code == 423
    assert user.is_locked is True


@pytest.mark.asyncio
async def test_lock_duration_is_15_minutes(monkeypatch):
    user = DummyUser()
    service = AuthService.__new__(AuthService)
    service.session = DummySession()
    service.user_repository = DummyRepo(user)
    service.audit_service = DummyAudit()
    monkeypatch.setattr("src.services.auth_service.verify_password", lambda p, h: False)

    for _ in range(5):
        with pytest.raises(HTTPException):
            await service.login("u", "bad")

    assert user.locked_until is not None
    delta = user.locked_until - datetime.now(timezone.utc)
    assert timedelta(minutes=14, seconds=30) <= delta <= timedelta(minutes=15, seconds=30)


@pytest.mark.asyncio
async def test_successful_login_resets_failed_attempts(monkeypatch):
    user = DummyUser()
    service = AuthService.__new__(AuthService)
    service.session = DummySession()
    service.user_repository = DummyRepo(user)
    service.audit_service = DummyAudit()

    monkeypatch.setattr("src.services.auth_service.verify_password", lambda p, h: False)
    with pytest.raises(HTTPException):
        await service.login("u", "bad")
    with pytest.raises(HTTPException):
        await service.login("u", "bad")
    assert user.failed_login_attempts == 2

    monkeypatch.setattr("src.services.auth_service.verify_password", lambda p, h: True)
    monkeypatch.setattr("src.services.auth_service.create_access_token", lambda sub: "a")
    monkeypatch.setattr("src.services.auth_service.create_refresh_token", lambda sub: "r")
    await service.login("u", "good")
    assert user.failed_login_attempts == 0


@pytest.mark.asyncio
async def test_locked_account_rejects_login(monkeypatch):
    user = DummyUser()
    user.is_locked = True
    user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=10)
    service = AuthService.__new__(AuthService)
    service.session = DummySession()
    service.user_repository = DummyRepo(user)
    service.audit_service = DummyAudit()
    monkeypatch.setattr("src.services.auth_service.verify_password", lambda p, h: True)

    with pytest.raises(HTTPException) as exc:
        await service.login("u", "good")
    assert exc.value.status_code == 423
