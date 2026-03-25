from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.operation_config import OperationConfig
from src.models.user import User, UserRole
from src.repositories.operation_config_repository import OperationConfigRepository
from src.schemas.operation_config import OperationConfigUpdateRequest


class OperationConfigService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = OperationConfigRepository(session)

    async def list_configs(self, current_user: User, offset: int, limit: int):
        self._require_admin(current_user)
        return await self.repository.list_configs(offset, limit)

    async def get_config(self, key: str, current_user: User) -> OperationConfig:
        self._require_admin(current_user)
        item = await self.repository.get_by_key(key)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")
        return item

    async def update_config(self, key: str, payload: OperationConfigUpdateRequest, current_user: User) -> OperationConfig:
        self._require_admin(current_user)
        item = await self.repository.get_by_key(key)
        if not item:
            item = OperationConfig(
                key=key,
                value=payload.value,
                rollout_percentage=payload.rollout_percentage,
                previous_value=None,
                previous_rollout_percentage=None,
                updated_by=current_user.id,
            )
            await self.repository.create(item)
        else:
            item.previous_value = item.value
            item.previous_rollout_percentage = item.rollout_percentage
            item.value = payload.value
            item.rollout_percentage = payload.rollout_percentage
            item.updated_by = current_user.id

        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def rollback(self, key: str, current_user: User) -> OperationConfig:
        self._require_admin(current_user)
        item = await self.repository.get_by_key(key)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config not found")
        if item.previous_value is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No previous value to rollback")

        item.value = item.previous_value
        item.rollout_percentage = item.previous_rollout_percentage if item.previous_rollout_percentage is not None else item.rollout_percentage
        item.previous_value = None
        item.previous_rollout_percentage = None
        item.updated_by = current_user.id
        await self.session.commit()
        await self.session.refresh(item)
        return item

    def _require_admin(self, current_user: User) -> None:
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
