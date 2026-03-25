from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_db, require_role
from src.models.user import User, UserRole
from src.schemas.promotion import (
    PromotionRuleCreateRequest,
    PromotionRuleListResponse,
    PromotionRuleResponse,
    PromotionRuleUpdateRequest,
)
from src.services.promotion_service import PromotionService

router = APIRouter(prefix="/api/promotions", tags=["promotions"])


def _to_response(rule) -> PromotionRuleResponse:
    return PromotionRuleResponse(
        id=rule.id,
        name=rule.name,
        type=rule.type,
        conditions=rule.conditions,
        discount_value=rule.discount_value,
        is_active=rule.is_active,
        priority=rule.priority,
        start_date=rule.start_date,
        end_date=rule.end_date,
        created_at=rule.created_at,
    )


@router.post("", response_model=PromotionRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_promotion(
    payload: PromotionRuleCreateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value, UserRole.store_manager.value])),
) -> PromotionRuleResponse:
    service = PromotionService(session=db)
    rule = await service.create(payload)
    return _to_response(rule)


@router.get("", response_model=PromotionRuleListResponse)
async def list_promotions(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value, UserRole.store_manager.value])),
) -> PromotionRuleListResponse:
    service = PromotionService(session=db)
    items, total = await service.list_rules(offset=offset, limit=limit)
    return PromotionRuleListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{id}", response_model=PromotionRuleResponse)
async def get_promotion(
    id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value, UserRole.store_manager.value])),
) -> PromotionRuleResponse:
    service = PromotionService(session=db)
    rule = await service.get(id)
    return _to_response(rule)


@router.put("/{id}", response_model=PromotionRuleResponse)
async def update_promotion(
    id: int,
    payload: PromotionRuleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value, UserRole.store_manager.value])),
) -> PromotionRuleResponse:
    service = PromotionService(session=db)
    rule = await service.update(id, payload)
    return _to_response(rule)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_promotion(
    id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value, UserRole.store_manager.value])),
) -> None:
    service = PromotionService(session=db)
    await service.delete(id)
