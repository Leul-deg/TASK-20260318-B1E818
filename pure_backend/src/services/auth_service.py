from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User, UserRole
from src.repositories.user_repository import UserRepository
from src.schemas.auth import RegisterRequest
from src.services.audit_service import AuditService
from src.utils.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_repository = UserRepository(session)
        self.audit_service = AuditService(session)

    async def register(self, payload: RegisterRequest) -> User:
        if payload.role == UserRole.admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin accounts cannot be self-registered",
            )

        allowed_roles = {
            UserRole.cashier,
            UserRole.store_manager,
            UserRole.project_applicant,
            UserRole.reviewer,
        }
        if payload.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid role for self-registration",
            )

        existing_user = await self.user_repository.get_by_username(payload.username)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already exists",
            )

        if len(payload.password) < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password must be at least 8 characters",
            )

        new_user = await self.user_repository.create_user(
            username=payload.username,
            hashed_password=hash_password(payload.password),
            role=payload.role,
            phone_number=payload.phone_number,
            id_number=payload.id_number,
        )
        await self.session.commit()
        await self.session.refresh(new_user)
        return new_user

    async def login(self, username: str, password: str, ip_address: str | None = None) -> tuple[str, str]:
        user = await self.user_repository.get_by_username(username)
        if not user:
            await self.audit_service.log_action(
                user_id=None,
                action="login_attempt_failed",
                resource_type="user",
                resource_id=None,
                ip_address=ip_address,
                before_snapshot={"username": username},
                after_snapshot={"reason": "user_not_found"},
            )
            await self.session.commit()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )

        now = datetime.now(timezone.utc)
        if user.is_locked:
            if user.locked_until is None:
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Account is locked. Contact support.",
                )

            locked_until = user.locked_until
            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(tzinfo=timezone.utc)

            if locked_until > now:
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Account is locked. Try again later.",
                )

            await self.user_repository.reset_login_failures(user)

        if not verify_password(password, user.hashed_password):
            failed_attempts = user.failed_login_attempts + 1
            locked_until = None

            if failed_attempts >= MAX_FAILED_ATTEMPTS:
                locked_until = now + timedelta(minutes=LOCK_MINUTES)

            await self.user_repository.update_login_failure(user, failed_attempts, locked_until)
            await self.audit_service.log_action(
                user_id=user.id,
                action="login_attempt_failed",
                resource_type="user",
                resource_id=user.id,
                ip_address=ip_address,
                before_snapshot={"failed_login_attempts": failed_attempts - 1},
                after_snapshot={"failed_login_attempts": failed_attempts, "locked_until": str(locked_until)},
            )
            await self.session.commit()

            if locked_until:
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Account locked for 15 minutes due to failed logins",
                )

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Inactive user",
            )

        before_failed_attempts = user.failed_login_attempts
        await self.user_repository.reset_login_failures(user)
        await self.audit_service.log_action(
            user_id=user.id,
            action="login_attempt_success",
            resource_type="user",
            resource_id=user.id,
            ip_address=ip_address,
            before_snapshot={"failed_attempts": before_failed_attempts},
            after_snapshot={"failed_attempts": 0, "status": "login_success"},
        )
        await self.session.commit()

        access_token = create_access_token(str(user.id))
        refresh_token = create_refresh_token(str(user.id))
        return access_token, refresh_token

    async def refresh(self, refresh_token: str) -> tuple[str, str]:
        try:
            payload = decode_token(refresh_token)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
            ) from exc

        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token type",
            )

        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token subject",
            )

        user = await self.user_repository.get_by_id(int(user_id))
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive",
            )

        new_access_token = create_access_token(str(user.id))
        new_refresh_token = create_refresh_token(str(user.id))
        return new_access_token, new_refresh_token

    async def get_current_user_from_access_token(self, access_token: str) -> User:
        try:
            payload = decode_token(access_token)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid access token",
            ) from exc

        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid access token type",
            )

        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid access token subject",
            )

        user = await self.user_repository.get_by_id(int(user_id))
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
            )

        now = datetime.now(timezone.utc)
        if user.is_locked and user.locked_until:
            locked_until = user.locked_until
            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(tzinfo=timezone.utc)
            if locked_until > now:
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="User account is locked",
                )

        if user.is_locked and user.locked_until is None:
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="User account is locked",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Inactive user",
            )

        return user

    async def log_sensitive_field_access(self, requester_id: int | None, user: User) -> None:
        if user.phone_number is not None:
            await self.audit_service.log_access(requester_id, "phone_number", "user", user.id)
        if user.id_number is not None:
            await self.audit_service.log_access(requester_id, "id_number", "user", user.id)
        if user.phone_number is not None or user.id_number is not None:
            await self.session.commit()

    async def update_current_user_profile(
        self,
        current_user: User,
        phone_number: str | None,
        id_number: str | None,
        ip_address: str | None = None,
    ) -> User:
        before_snapshot = {
            "phone_number": current_user.phone_number,
            "id_number": current_user.id_number,
        }

        current_user.phone_number = phone_number
        current_user.id_number = id_number

        await self.audit_service.log_action(
            user_id=current_user.id,
            action="profile_sensitive_update",
            resource_type="user",
            resource_id=current_user.id,
            ip_address=ip_address,
            before_snapshot=before_snapshot,
            after_snapshot={"phone_number": phone_number, "id_number": id_number},
        )
        await self.session.commit()
        await self.session.refresh(current_user)
        await self.log_sensitive_field_access(current_user.id, current_user)
        return current_user

    async def change_user_role(
        self,
        target_user_id: int,
        new_role: UserRole,
        current_user: User,
        ip_address: str | None = None,
    ) -> User:
        target_user = await self.user_repository.get_by_id(target_user_id)
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        old_role = target_user.role
        if old_role == new_role:
            return target_user

        target_user.role = new_role
        await self.audit_service.log_action(
            user_id=current_user.id,
            action="permission_change",
            resource_type="user",
            resource_id=target_user.id,
            ip_address=ip_address,
            before_snapshot={"role": old_role.value},
            after_snapshot={"role": new_role.value},
        )
        await self.session.commit()
        await self.session.refresh(target_user)
        return target_user


def parse_roles(allowed_roles: list[str]) -> set[UserRole]:
    parsed_roles: set[UserRole] = set()
    for role in allowed_roles:
        parsed_roles.add(UserRole(role))
    return parsed_roles
