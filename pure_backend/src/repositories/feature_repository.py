from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.feature import FeatureDefinition, FeatureValue


class FeatureRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_definition(self, item: FeatureDefinition) -> FeatureDefinition:
        self.session.add(item)
        await self.session.flush()
        return item

    async def get_definition_by_id(self, feature_id: int) -> FeatureDefinition | None:
        stmt = select(FeatureDefinition).where(FeatureDefinition.id == feature_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_definition_by_name(self, name: str) -> FeatureDefinition | None:
        stmt = select(FeatureDefinition).where(FeatureDefinition.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_definitions(self, offset: int, limit: int) -> tuple[list[FeatureDefinition], int]:
        stmt = select(FeatureDefinition).order_by(FeatureDefinition.id.desc()).offset(offset).limit(limit)
        count_stmt = select(func.count(FeatureDefinition.id))
        result = await self.session.execute(stmt)
        total = await self.session.execute(count_stmt)
        return list(result.scalars().all()), int(total.scalar_one())

    async def delete_definition(self, item: FeatureDefinition) -> None:
        await self.session.delete(item)
        await self.session.flush()

    async def get_latest_value(self, feature_id: int, entity_type: str, entity_id: str) -> FeatureValue | None:
        stmt = (
            select(FeatureValue)
            .where(
                FeatureValue.feature_id == feature_id,
                FeatureValue.entity_type == entity_type,
                FeatureValue.entity_id == entity_id,
            )
            .order_by(FeatureValue.calculated_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_value(
        self,
        feature_id: int,
        entity_type: str,
        entity_id: str,
        value: dict,
        calculated_at: datetime,
        expires_at: datetime,
        lineage: dict | None,
    ) -> FeatureValue:
        existing = await self.get_latest_value(feature_id, entity_type, entity_id)
        if existing:
            existing.value = value
            existing.calculated_at = calculated_at
            existing.expires_at = expires_at
            existing.lineage = lineage
            await self.session.flush()
            return existing

        item = FeatureValue(
            feature_id=feature_id,
            entity_type=entity_type,
            entity_id=entity_id,
            value=value,
            calculated_at=calculated_at,
            expires_at=expires_at,
            lineage=lineage,
        )
        self.session.add(item)
        await self.session.flush()
        return item
