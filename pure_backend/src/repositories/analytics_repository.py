from datetime import datetime

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.after_sales import AfterSalesOrder
from src.models.order import Order, OrderStatus
from src.models.payment import PaymentRecord


class AnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_order_stats_for_date(self, start: datetime, end: datetime) -> dict:
        settled_count_stmt = select(func.count(Order.id)).where(
            Order.status == OrderStatus.settled,
            Order.created_at >= start,
            Order.created_at <= end,
        )
        settled_count = int((await self.session.execute(settled_count_stmt)).scalar_one())

        total_orders_stmt = select(func.count(Order.id)).where(Order.created_at >= start, Order.created_at <= end)
        total_orders = int((await self.session.execute(total_orders_stmt)).scalar_one())

        order_revenue_stmt = select(func.coalesce(func.sum(Order.grand_total), 0)).where(
            Order.status == OrderStatus.settled,
            Order.created_at >= start,
            Order.created_at <= end,
        )
        order_revenue = float((await self.session.execute(order_revenue_stmt)).scalar_one())

        payment_revenue_stmt = (
            select(func.coalesce(func.sum(PaymentRecord.amount), 0))
            .join(Order, Order.id == PaymentRecord.order_id)
            .where(
                Order.status == OrderStatus.settled,
                Order.created_at >= start,
                Order.created_at <= end,
            )
        )
        payment_revenue = float((await self.session.execute(payment_revenue_stmt)).scalar_one())

        return {
            "settled_count": settled_count,
            "total_orders": total_orders,
            "order_revenue": round(order_revenue, 2),
            "payment_revenue": round(payment_revenue, 2),
        }

    async def get_active_users_for_date(self, start: datetime, end: datetime) -> int:
        stmt = select(func.count(distinct(Order.user_id))).where(Order.created_at >= start, Order.created_at <= end)
        return int((await self.session.execute(stmt)).scalar_one())

    async def get_dispute_count_for_date(self, start: datetime, end: datetime) -> int:
        stmt = select(func.count(AfterSalesOrder.id)).where(
            AfterSalesOrder.created_at >= start,
            AfterSalesOrder.created_at <= end,
        )
        return int((await self.session.execute(stmt)).scalar_one())
