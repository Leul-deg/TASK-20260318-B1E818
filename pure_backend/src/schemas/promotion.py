from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from src.models.promotion import PromotionType


class PromotionRuleCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    type: PromotionType
    conditions: dict
    discount_value: Decimal = Field(ge=0)
    is_active: bool = True
    priority: int = 100
    start_date: datetime | None = None
    end_date: datetime | None = None


class PromotionRuleUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    type: PromotionType | None = None
    conditions: dict | None = None
    discount_value: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None
    priority: int | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None


class PromotionRuleResponse(BaseModel):
    id: int
    name: str
    type: PromotionType
    conditions: dict
    discount_value: Decimal
    is_active: bool
    priority: int
    start_date: datetime | None
    end_date: datetime | None
    created_at: datetime


class PromotionRuleListResponse(BaseModel):
    items: list[PromotionRuleResponse]
    total: int
    offset: int
    limit: int
