from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from src.models.order import OrderStatus


class WholeOrderDiscount(BaseModel):
    type: str = Field(pattern="^(percentage|fixed)$")
    value: Decimal = Field(gt=0)


class CreateOrderRequest(BaseModel):
    whole_order_discount: WholeOrderDiscount | None = None


class OrderLineResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    discount_amount: Decimal
    promotion_id: int | None


class OrderResponse(BaseModel):
    id: int
    order_number: str
    user_id: int
    status: OrderStatus
    subtotal: Decimal
    discount_total: Decimal
    grand_total: Decimal
    created_at: datetime
    settled_at: datetime | None
    voided_at: datetime | None
    lines: list[OrderLineResponse] = []


class OrderListResponse(BaseModel):
    items: list[OrderResponse]
    total: int
    offset: int
    limit: int


class ReceiptStoreInfo(BaseModel):
    name: str
    address: str
    phone: str


class ReceiptPaymentInfo(BaseModel):
    method: str
    status: str


class ReceiptResponse(BaseModel):
    order_number: str
    timestamp: datetime
    store: ReceiptStoreInfo
    lines: list[OrderLineResponse]
    subtotal: Decimal
    discount_total: Decimal
    grand_total: Decimal
    payment: ReceiptPaymentInfo
