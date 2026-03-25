from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.after_sales import AfterSalesLine, AfterSalesOrder
from src.models.order import Order


class AfterSalesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, after_sales_id: int, user_id: int | None = None) -> AfterSalesOrder | None:
        stmt = select(AfterSalesOrder).where(AfterSalesOrder.id == after_sales_id)
        if user_id is not None:
            stmt = stmt.join(Order, Order.id == AfterSalesOrder.original_order_id).where(Order.user_id == user_id)
        stmt = stmt.options(selectinload(AfterSalesOrder.lines))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(self, idempotency_key: str) -> AfterSalesOrder | None:
        stmt = (
            select(AfterSalesOrder)
            .where(AfterSalesOrder.idempotency_key == idempotency_key)
            .options(selectinload(AfterSalesOrder.lines))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_order(self, order: AfterSalesOrder) -> AfterSalesOrder:
        self.session.add(order)
        await self.session.flush()
        return order

    async def create_line(self, line: AfterSalesLine) -> AfterSalesLine:
        self.session.add(line)
        await self.session.flush()
        return line

    async def list_orders(
        self,
        offset: int,
        limit: int,
        user_id: int | None = None,
    ) -> tuple[list[AfterSalesOrder], int]:
        stmt = select(AfterSalesOrder)
        count_stmt = select(func.count(AfterSalesOrder.id))

        if user_id is not None:
            stmt = stmt.join(Order, Order.id == AfterSalesOrder.original_order_id).where(Order.user_id == user_id)
            count_stmt = count_stmt.join(Order, Order.id == AfterSalesOrder.original_order_id).where(
                Order.user_id == user_id
            )

        stmt = stmt.options(selectinload(AfterSalesOrder.lines)).order_by(AfterSalesOrder.id.desc())
        stmt = stmt.offset(offset).limit(limit)

        items_result = await self.session.execute(stmt)
        total_result = await self.session.execute(count_stmt)
        return list(items_result.scalars().all()), int(total_result.scalar_one())

    async def list_for_original_order(self, original_order_id: int) -> list[AfterSalesOrder]:
        stmt = (
            select(AfterSalesOrder)
            .where(AfterSalesOrder.original_order_id == original_order_id)
            .options(selectinload(AfterSalesOrder.lines))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
