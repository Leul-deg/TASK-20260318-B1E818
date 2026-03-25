from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.order import Order, OrderLine, OrderStatus


class OrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_order(self, order: Order) -> Order:
        self.session.add(order)
        await self.session.flush()
        return order

    async def create_order_line(self, line: OrderLine) -> OrderLine:
        self.session.add(line)
        await self.session.flush()
        return line

    async def get_by_id(
        self,
        order_id: int,
        user_id: int | None = None,
    ) -> Order | None:
        stmt = select(Order).where(Order.id == order_id)
        if user_id is not None:
            stmt = stmt.where(Order.user_id == user_id)
        stmt = stmt.options(selectinload(Order.lines))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_orders(
        self,
        offset: int,
        limit: int,
        status: OrderStatus | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        user_id: int | None = None,
    ) -> tuple[list[Order], int]:
        stmt = select(Order)
        count_stmt = select(func.count(Order.id))

        if user_id is not None:
            stmt = stmt.where(Order.user_id == user_id)
            count_stmt = count_stmt.where(Order.user_id == user_id)

        if status is not None:
            stmt = stmt.where(Order.status == status)
            count_stmt = count_stmt.where(Order.status == status)
        if start_date is not None:
            stmt = stmt.where(Order.created_at >= start_date)
            count_stmt = count_stmt.where(Order.created_at >= start_date)
        if end_date is not None:
            stmt = stmt.where(Order.created_at <= end_date)
            count_stmt = count_stmt.where(Order.created_at <= end_date)

        stmt = stmt.options(selectinload(Order.lines)).order_by(Order.id.desc()).offset(offset).limit(limit)
        items_result = await self.session.execute(stmt)
        total_result = await self.session.execute(count_stmt)
        return list(items_result.scalars().all()), int(total_result.scalar_one())

    async def get_pending_expired(self, before_time: datetime) -> list[Order]:
        stmt = (
            select(Order)
            .where(Order.status == OrderStatus.pending)
            .where(Order.created_at <= before_time)
            .options(selectinload(Order.lines))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
