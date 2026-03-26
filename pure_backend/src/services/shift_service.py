from datetime import date

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.shift import Shift, ShiftStatus
from src.models.user import User, UserRole
from src.repositories.shift_repository import ShiftRepository
from src.services.audit_service import AuditService
from src.schemas.shift import ShiftCreate


class ShiftService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = ShiftRepository(session)
        self.audit_service = AuditService(session)

    async def create_shift(self, payload: ShiftCreate, current_user: User) -> Shift:
        self._require_manager_role(current_user)
        if payload.end_time <= payload.start_time:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="end_time must be after start_time")

        shift = Shift(
            user_id=payload.user_id,
            shift_date=payload.shift_date,
            start_time=payload.start_time,
            end_time=payload.end_time,
            status=ShiftStatus.scheduled,
        )
        await self.repository.create(shift)
        await self.session.commit()
        await self.session.refresh(shift)
        return shift

    async def list_shifts(self, current_user: User, shift_date: date | None) -> list[Shift]:
        self._require_manager_role(current_user)
        return await self.repository.list_shifts(shift_date=shift_date)

    async def checkin(self, shift_id: int, current_user: User) -> Shift:
        self._require_manager_role(current_user)
        shift = await self._get_shift_or_404(shift_id)
        if shift.status != ShiftStatus.scheduled:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only scheduled shifts can be checked in")
        return await self._transition_status(shift, ShiftStatus.checked_in, current_user)

    async def checkout(self, shift_id: int, current_user: User) -> Shift:
        self._require_manager_role(current_user)
        shift = await self._get_shift_or_404(shift_id)
        if shift.status != ShiftStatus.checked_in:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only checked_in shifts can be checked out")
        return await self._transition_status(shift, ShiftStatus.checked_out, current_user)

    async def cancel(self, shift_id: int, current_user: User) -> Shift:
        self._require_manager_role(current_user)
        shift = await self._get_shift_or_404(shift_id)
        if shift.status == ShiftStatus.checked_out:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Checked out shifts cannot be cancelled")
        if shift.status == ShiftStatus.cancelled:
            return shift
        return await self._transition_status(shift, ShiftStatus.cancelled, current_user)

    async def _get_shift_or_404(self, shift_id: int) -> Shift:
        shift = await self.repository.get_by_id(shift_id)
        if not shift:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shift not found")
        return shift

    async def _transition_status(self, shift: Shift, new_status: ShiftStatus, current_user: User) -> Shift:
        old_status = shift.status
        shift.status = new_status

        await self.audit_service.log_action(
            user_id=current_user.id,
            action="shift_change",
            resource_type="shift",
            resource_id=shift.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"status": old_status.value},
            after_snapshot={"status": new_status.value},
        )
        await self.session.commit()
        await self.session.refresh(shift)
        return shift

    def _require_manager_role(self, current_user: User) -> None:
        if current_user.role not in {UserRole.admin, UserRole.store_manager}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role permissions")
