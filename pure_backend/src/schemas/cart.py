from decimal import Decimal

from pydantic import BaseModel, Field


class CartAddItemRequest(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class CartUpdateItemRequest(BaseModel):
    quantity: int = Field(gt=0)


class CartItemResponse(BaseModel):
    item_id: int
    product_id: int
    barcode: str
    internal_code: str
    name: str
    price: Decimal
    quantity: int
    line_total: Decimal


class CartResponse(BaseModel):
    cart_id: int
    user_id: int
    items: list[CartItemResponse]
    total_items: int
    total_amount: Decimal
