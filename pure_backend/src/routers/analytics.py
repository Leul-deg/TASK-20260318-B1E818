from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User, UserRole
from src.schemas.analytics import DailyAnalyticsResponse
from src.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _require_analytics_role(current_user: User) -> None:
    if current_user.role not in {UserRole.admin, UserRole.store_manager}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role permissions")


@router.get("/daily", response_model=DailyAnalyticsResponse)
async def daily_analytics(
    date: date = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DailyAnalyticsResponse:
    _require_analytics_role(current_user)
    service = AnalyticsService(db)
    data = await service.daily_metrics(date)
    return DailyAnalyticsResponse(**data)


@router.get("/export")
async def export_analytics(
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_analytics_role(current_user)
    if end_date < start_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="end_date must be >= start_date")
    service = AnalyticsService(db)
    csv_data = await service.export_csv(start_date, end_date)
    return StreamingResponse(
        iter([csv_data]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=operation_analytics.csv"},
    )
