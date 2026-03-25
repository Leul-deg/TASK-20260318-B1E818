from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.payment import PaymentRecord


class PaymentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_payment(self, payment: PaymentRecord) -> PaymentRecord:
        self.session.add(payment)
        await self.session.flush()
        return payment

    async def list_by_order_id(self, order_id: int) -> list[PaymentRecord]:
        stmt = select(PaymentRecord).where(PaymentRecord.order_id == order_id).order_by(PaymentRecord.id.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def sum_paid_for_order(self, order_id: int):
        stmt = select(func.coalesce(func.sum(PaymentRecord.amount), 0)).where(PaymentRecord.order_id == order_id)
        result = await self.session.execute(stmt)
        return result.scalar_one()
