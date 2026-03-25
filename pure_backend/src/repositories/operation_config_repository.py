from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.operation_config import OperationConfig


class OperationConfigRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_configs(self, offset: int, limit: int) -> tuple[list[OperationConfig], int]:
        stmt = select(OperationConfig).order_by(OperationConfig.id.desc()).offset(offset).limit(limit)
        count_stmt = select(func.count(OperationConfig.id))
        result = await self.session.execute(stmt)
        total = await self.session.execute(count_stmt)
        return list(result.scalars().all()), int(total.scalar_one())

    async def get_by_key(self, key: str) -> OperationConfig | None:
        stmt = select(OperationConfig).where(OperationConfig.key == key)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, item: OperationConfig) -> OperationConfig:
        self.session.add(item)
        await self.session.flush()
        return item
