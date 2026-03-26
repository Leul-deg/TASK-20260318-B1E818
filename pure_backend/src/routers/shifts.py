from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User
from src.schemas.shift import ShiftCreate, ShiftResponse
from src.services.shift_service import ShiftService

router = APIRouter(prefix="/api/shifts", tags=["shifts"])


def _to_response(shift) -> ShiftResponse:
    return ShiftResponse(
        id=shift.id,
        user_id=shift.user_id,
        shift_date=shift.shift_date,
        start_time=shift.start_time,
        end_time=shift.end_time,
        status=shift.status,
        created_at=shift.created_at,
        updated_at=shift.updated_at,
    )


@router.post("", response_model=ShiftResponse, status_code=status.HTTP_201_CREATED)
async def create_shift(
    payload: ShiftCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ShiftResponse:
    service = ShiftService(db)
    shift = await service.create_shift(payload, current_user)
    return _to_response(shift)


@router.get("", response_model=list[ShiftResponse])
async def list_shifts(
    shift_date: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ShiftResponse]:
    service = ShiftService(db)
    items = await service.list_shifts(current_user, shift_date)
    return [_to_response(item) for item in items]


@router.post("/{id}/checkin", response_model=ShiftResponse)
async def checkin_shift(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ShiftResponse:
    service = ShiftService(db)
    shift = await service.checkin(id, current_user)
    return _to_response(shift)


@router.post("/{id}/checkout", response_model=ShiftResponse)
async def checkout_shift(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ShiftResponse:
    service = ShiftService(db)
    shift = await service.checkout(id, current_user)
    return _to_response(shift)


@router.post("/{id}/cancel", response_model=ShiftResponse)
async def cancel_shift(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ShiftResponse:
    service = ShiftService(db)
    shift = await service.cancel(id, current_user)
    return _to_response(shift)
