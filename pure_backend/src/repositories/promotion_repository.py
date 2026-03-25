from datetime import datetime, timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.promotion import PromotionRule


class PromotionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, rule: PromotionRule) -> PromotionRule:
        self.session.add(rule)
        await self.session.flush()
        return rule

    async def get_by_id(self, rule_id: int) -> PromotionRule | None:
        stmt = select(PromotionRule).where(PromotionRule.id == rule_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_rules(self, offset: int, limit: int) -> tuple[list[PromotionRule], int]:
        list_stmt = select(PromotionRule).order_by(PromotionRule.priority.asc(), PromotionRule.id.desc())
        list_stmt = list_stmt.offset(offset).limit(limit)
        count_stmt = select(func.count(PromotionRule.id))

        items_result = await self.session.execute(list_stmt)
        total_result = await self.session.execute(count_stmt)
        return list(items_result.scalars().all()), int(total_result.scalar_one())

    async def get_active_rules(self, at_time: datetime | None = None) -> list[PromotionRule]:
        now = at_time or datetime.now(timezone.utc)
        stmt = (
            select(PromotionRule)
            .where(PromotionRule.is_active.is_(True))
            .where(
                and_(
                    or_(PromotionRule.start_date.is_(None), PromotionRule.start_date <= now),
                    or_(PromotionRule.end_date.is_(None), PromotionRule.end_date >= now),
                )
            )
            .order_by(PromotionRule.priority.asc(), PromotionRule.id.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
