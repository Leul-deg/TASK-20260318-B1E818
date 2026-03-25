from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from src.models.payment import PaymentMethod


class PaymentCreateRequest(BaseModel):
    method: PaymentMethod
    amount: Decimal = Field(gt=0)
    reference_number: str | None = Field(default=None, max_length=128)


class PaymentResponse(BaseModel):
    id: int
    order_id: int
    method: PaymentMethod
    amount: Decimal
    reference_number: str | None
    created_at: datetime


class PaymentListResponse(BaseModel):
    items: list[PaymentResponse]
    total_paid: Decimal
    remaining_due: Decimal
    order_status: str
