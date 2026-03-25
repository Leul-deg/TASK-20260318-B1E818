from decimal import Decimal
from datetime import datetime

from pydantic import BaseModel, Field

from src.models.product import ProductStatus


class ProductCreateRequest(BaseModel):
    barcode: str = Field(min_length=1, max_length=100)
    pinyin_code: str | None = Field(default=None, max_length=100)
    internal_code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    price: Decimal = Field(gt=0)
    category: str | None = Field(default=None, max_length=100)
    stock: int = Field(ge=0)
    status: ProductStatus = ProductStatus.active


class ProductUpdateRequest(BaseModel):
    barcode: str | None = Field(default=None, min_length=1, max_length=100)
    pinyin_code: str | None = Field(default=None, max_length=100)
    internal_code: str | None = Field(default=None, min_length=1, max_length=100)
    name: str | None = Field(default=None, min_length=1, max_length=255)
    price: Decimal | None = Field(default=None, gt=0)
    category: str | None = Field(default=None, max_length=100)
    stock: int | None = Field(default=None, ge=0)
    status: ProductStatus | None = None


class ProductResponse(BaseModel):
    id: int
    barcode: str
    pinyin_code: str | None
    internal_code: str
    name: str
    price: Decimal
    category: str | None
    stock: int
    status: ProductStatus
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    total: int
    offset: int
    limit: int
