from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User
from src.schemas.operation_config import (
    OperationConfigListResponse,
    OperationConfigResponse,
    OperationConfigUpdateRequest,
)
from src.services.operation_config_service import OperationConfigService

router = APIRouter(prefix="/api/config", tags=["operation-config"])


def _to_response(item) -> OperationConfigResponse:
    return OperationConfigResponse(
        id=item.id,
        key=item.key,
        value=item.value,
        rollout_percentage=item.rollout_percentage,
        previous_value=item.previous_value,
        previous_rollout_percentage=item.previous_rollout_percentage,
        updated_by=item.updated_by,
        updated_at=item.updated_at,
    )


@router.get("", response_model=OperationConfigListResponse)
async def list_configs(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OperationConfigListResponse:
    service = OperationConfigService(db)
    items, total = await service.list_configs(current_user, offset, limit)
    return OperationConfigListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{key}", response_model=OperationConfigResponse)
async def get_config(
    key: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OperationConfigResponse:
    service = OperationConfigService(db)
    item = await service.get_config(key, current_user)
    return _to_response(item)


@router.put("/{key}", response_model=OperationConfigResponse)
async def update_config(
    key: str,
    payload: OperationConfigUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OperationConfigResponse:
    service = OperationConfigService(db)
    item = await service.update_config(key, payload, current_user)
    return _to_response(item)


@router.post("/{key}/rollback", response_model=OperationConfigResponse)
async def rollback_config(
    key: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OperationConfigResponse:
    service = OperationConfigService(db)
    item = await service.rollback(key, current_user)
    return _to_response(item)
