from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from src.models.after_sales import AfterSalesStatus, AfterSalesType


class AfterSalesLineCreateRequest(BaseModel):
    original_order_line_id: int
    quantity: int = Field(gt=0)


class AfterSalesCreateRequest(BaseModel):
    original_order_id: int
    type: AfterSalesType
    reason: str = Field(min_length=1, max_length=500)
    lines: list[AfterSalesLineCreateRequest]


class AfterSalesRejectRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AfterSalesLineResponse(BaseModel):
    id: int
    original_order_line_id: int
    product_id: int
    quantity: int
    unit_refund_price: Decimal


class AfterSalesOrderResponse(BaseModel):
    id: int
    original_order_id: int
    type: AfterSalesType
    status: AfterSalesStatus
    reason: str
    rejection_reason: str | None = None
    refund_amount: Decimal
    idempotency_key: str
    created_at: datetime
    completed_at: datetime | None
    lines: list[AfterSalesLineResponse]


class AfterSalesListResponse(BaseModel):
    items: list[AfterSalesOrderResponse]
    total: int
    offset: int
    limit: int
