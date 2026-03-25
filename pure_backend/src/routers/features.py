from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User
from src.schemas.feature import (
    FeatureDefinitionCreateRequest,
    FeatureDefinitionListResponse,
    FeatureDefinitionResponse,
    FeatureDefinitionUpdateRequest,
    FeatureValueResponse,
    FeatureVerifyResponse,
)
from src.services.feature_service import FeatureService

router = APIRouter(prefix="/api/features", tags=["features"])


def _to_definition(item) -> FeatureDefinitionResponse:
    return FeatureDefinitionResponse(
        id=item.id,
        name=item.name,
        description=item.description,
        calculation_type=item.calculation_type,
        parameters=item.parameters,
        ttl_seconds=item.ttl_seconds,
        created_at=item.created_at,
    )


@router.post("", response_model=FeatureDefinitionResponse, status_code=status.HTTP_201_CREATED)
async def create_feature(
    payload: FeatureDefinitionCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeatureDefinitionResponse:
    service = FeatureService(db)
    item = await service.create_definition(payload, current_user)
    return _to_definition(item)


@router.get("", response_model=FeatureDefinitionListResponse)
async def list_features(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeatureDefinitionListResponse:
    service = FeatureService(db)
    items, total = await service.list_definitions(current_user, offset, limit)
    return FeatureDefinitionListResponse(
        items=[_to_definition(item) for item in items],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{feature_id}", response_model=FeatureDefinitionResponse)
async def get_feature(feature_id: int, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    service = FeatureService(db)
    item = await service.get_definition(feature_id, current_user)
    return _to_definition(item)


@router.put("/{feature_id}", response_model=FeatureDefinitionResponse)
async def update_feature(
    feature_id: int,
    payload: FeatureDefinitionUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeatureDefinitionResponse:
    service = FeatureService(db)
    item = await service.update_definition(feature_id, payload, current_user)
    return _to_definition(item)


@router.delete("/{feature_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_feature(
    feature_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    service = FeatureService(db)
    await service.delete_definition(feature_id, current_user)


@router.get("/{feature_id}/values", response_model=FeatureValueResponse)
async def get_feature_values(
    feature_id: int,
    entity_type: str,
    entity_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeatureValueResponse:
    service = FeatureService(db)
    out = await service.get_feature_value(feature_id, entity_type, entity_id, current_user)
    return FeatureValueResponse(**out)


@router.get("/{feature_id}/verify", response_model=FeatureVerifyResponse)
async def verify_feature(
    feature_id: int,
    entity_type: str = Query(default="user"),
    entity_id: str = Query(default="0"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FeatureVerifyResponse:
    service = FeatureService(db)
    out = await service.verify_feature(feature_id, current_user, entity_type, entity_id)
    return FeatureVerifyResponse(**out)
