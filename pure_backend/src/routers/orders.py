from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.order import OrderStatus
from src.models.user import User
from src.schemas.order import (
    CreateOrderRequest,
    OrderLineResponse,
    OrderListResponse,
    OrderResponse,
    ReceiptPaymentInfo,
    ReceiptResponse,
    ReceiptStoreInfo,
)
from src.schemas.payment import PaymentCreateRequest, PaymentListResponse, PaymentResponse
from src.services.order_service import OrderService

router = APIRouter(prefix="/api/orders", tags=["orders"])


def _line_to_response(line) -> OrderLineResponse:
    return OrderLineResponse(
        id=line.id,
        product_id=line.product_id,
        product_name=line.product_name,
        unit_price=line.unit_price,
        quantity=line.quantity,
        line_total=line.line_total,
        discount_amount=line.discount_amount,
        promotion_id=line.promotion_id,
    )


def _order_to_response(order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        order_number=order.order_number,
        user_id=order.user_id,
        status=order.status,
        subtotal=order.subtotal,
        discount_total=order.discount_total,
        grand_total=order.grand_total,
        created_at=order.created_at,
        settled_at=order.settled_at,
        voided_at=order.voided_at,
        lines=[_line_to_response(line) for line in order.lines],
    )


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: CreateOrderRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderResponse:
    service = OrderService(db)
    order = await service.create_order_from_cart(
        current_user=current_user,
        whole_order_discount=(payload.whole_order_discount.model_dump() if payload.whole_order_discount else None),
    )
    return _order_to_response(order)


@router.get("", response_model=OrderListResponse)
async def list_orders(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: OrderStatus | None = Query(default=None, alias="status"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderListResponse:
    service = OrderService(db)
    orders, total = await service.list_orders(current_user, offset, limit, status_filter, start_date, end_date)
    return OrderListResponse(
        items=[_order_to_response(order) for order in orders],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{id}", response_model=OrderResponse)
async def get_order(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderResponse:
    service = OrderService(db)
    order = await service.get_order(id, current_user)
    return _order_to_response(order)


@router.post("/{id}/void", response_model=OrderResponse)
async def void_order(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrderResponse:
    service = OrderService(db)
    order = await service.void_order(id, current_user)
    return _order_to_response(order)


@router.get("/{id}/receipt", response_model=ReceiptResponse)
async def get_receipt(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReceiptResponse:
    service = OrderService(db)
    receipt = await service.get_receipt(id, current_user)
    return ReceiptResponse(
        order_number=receipt["order_number"],
        timestamp=receipt["timestamp"],
        store=ReceiptStoreInfo(**receipt["store"]),
        lines=[OrderLineResponse(**line) for line in receipt["lines"]],
        subtotal=receipt["subtotal"],
        discount_total=receipt["discount_total"],
        grand_total=receipt["grand_total"],
        payment=ReceiptPaymentInfo(**receipt["payment"]),
    )


@router.post("/{id}/payments", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
async def add_payment(
    id: int,
    payload: PaymentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaymentResponse:
    service = OrderService(db)
    payment, _, _, _ = await service.add_payment(
        order_id=id,
        current_user=current_user,
        method=payload.method,
        amount=payload.amount,
        reference_number=payload.reference_number,
    )
    return PaymentResponse(
        id=payment.id,
        order_id=payment.order_id,
        method=payment.method,
        amount=payment.amount,
        reference_number=payment.reference_number,
        created_at=payment.created_at,
    )


@router.get("/{id}/payments", response_model=PaymentListResponse)
async def list_payments(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaymentListResponse:
    service = OrderService(db)
    payments, total_paid, remaining_due, order_status = await service.list_payments(id, current_user)
    return PaymentListResponse(
        items=[
            PaymentResponse(
                id=payment.id,
                order_id=payment.order_id,
                method=payment.method,
                amount=payment.amount,
                reference_number=payment.reference_number,
                created_at=payment.created_at,
            )
            for payment in payments
        ],
        total_paid=total_paid,
        remaining_due=remaining_due,
        order_status=order_status,
    )
