from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User
from src.schemas.after_sales import (
    AfterSalesCreateRequest,
    AfterSalesLineResponse,
    AfterSalesListResponse,
    AfterSalesOrderResponse,
    AfterSalesRejectRequest,
)
from src.services.after_sales_service import AfterSalesService

router = APIRouter(prefix="/api/after-sales", tags=["after-sales"])


def _to_response(order) -> AfterSalesOrderResponse:
    return AfterSalesOrderResponse(
        id=order.id,
        original_order_id=order.original_order_id,
        type=order.type,
        status=order.status,
        reason=order.reason,
        rejection_reason=order.rejection_reason,
        refund_amount=order.refund_amount,
        idempotency_key=order.idempotency_key,
        created_at=order.created_at,
        completed_at=order.completed_at,
        lines=[
            AfterSalesLineResponse(
                id=line.id,
                original_order_line_id=line.original_order_line_id,
                product_id=line.product_id,
                quantity=line.quantity,
                unit_refund_price=line.unit_refund_price,
            )
            for line in order.lines
        ],
    )


@router.post("", response_model=AfterSalesOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_after_sales(
    payload: AfterSalesCreateRequest,
    idempotency_key: str | None = Header(default=None, alias="idempotency_key"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AfterSalesOrderResponse:
    if not idempotency_key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing idempotency_key header")

    service = AfterSalesService(db)
    record = await service.create_request(payload, idempotency_key, current_user)
    return _to_response(record)


@router.get("", response_model=AfterSalesListResponse)
async def list_after_sales(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AfterSalesListResponse:
    service = AfterSalesService(db)
    items, total = await service.list_requests(offset=offset, limit=limit, current_user=current_user)
    return AfterSalesListResponse(
        items=[_to_response(item) for item in items],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{id}", response_model=AfterSalesOrderResponse)
async def get_after_sales(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AfterSalesOrderResponse:
    service = AfterSalesService(db)
    record = await service.get_by_id(id, current_user)
    return _to_response(record)


@router.post("/{id}/approve", response_model=AfterSalesOrderResponse)
async def approve_after_sales(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AfterSalesOrderResponse:
    service = AfterSalesService(db)
    record = await service.approve(id, current_user)
    return _to_response(record)


@router.post("/{id}/complete", response_model=AfterSalesOrderResponse)
async def complete_after_sales(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AfterSalesOrderResponse:
    service = AfterSalesService(db)
    record = await service.complete(id, current_user)
    return _to_response(record)


@router.post("/{id}/reject", response_model=AfterSalesOrderResponse)
async def reject_after_sales(
    id: int,
    payload: AfterSalesRejectRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AfterSalesOrderResponse:
    service = AfterSalesService(db)
    record = await service.reject(id, payload.reason, current_user)
    return _to_response(record)
