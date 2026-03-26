from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.shift import Shift


class ShiftRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, shift: Shift) -> Shift:
        self.session.add(shift)
        await self.session.flush()
        return shift

    async def get_by_id(self, shift_id: int) -> Shift | None:
        stmt = select(Shift).where(Shift.id == shift_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_shifts(self, shift_date: date | None = None) -> list[Shift]:
        stmt = select(Shift)
        if shift_date is not None:
            stmt = stmt.where(Shift.shift_date == shift_date)
        stmt = stmt.order_by(Shift.shift_date.desc(), Shift.start_time.asc(), Shift.id.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
