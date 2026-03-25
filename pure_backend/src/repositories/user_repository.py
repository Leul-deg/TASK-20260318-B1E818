from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User, UserRole


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, user_id: int) -> User | None:
        stmt = select(User).where(User.id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_role(self, role: UserRole) -> list[User]:
        stmt = select(User).where(User.role == role, User.is_active.is_(True))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_user(
        self,
        username: str,
        hashed_password: str,
        role: UserRole,
        phone_number: str | None = None,
        id_number: str | None = None,
    ) -> User:
        user = User(
            username=username,
            hashed_password=hashed_password,
            role=role,
            is_active=True,
            is_locked=False,
            failed_login_attempts=0,
            phone_number=phone_number,
            id_number=id_number,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def update_login_failure(self, user: User, failed_attempts: int, locked_until: datetime | None) -> None:
        user.failed_login_attempts = failed_attempts
        user.locked_until = locked_until
        user.is_locked = locked_until is not None
        await self.session.flush()

    async def reset_login_failures(self, user: User) -> None:
        user.failed_login_attempts = 0
        user.is_locked = False
        user.locked_until = None
        await self.session.flush()
