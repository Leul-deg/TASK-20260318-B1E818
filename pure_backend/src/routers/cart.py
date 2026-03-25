from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db
from src.models.user import User
from src.schemas.cart import CartAddItemRequest, CartResponse, CartUpdateItemRequest
from src.services.cart_service import CartService

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.post("/items", response_model=CartResponse)
async def add_cart_item(
    payload: CartAddItemRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartResponse:
    service = CartService(db)
    return await service.add_item(current_user, payload)


@router.get("", response_model=CartResponse)
async def get_cart(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartResponse:
    service = CartService(db)
    return await service.get_cart(current_user)


@router.put("/items/{item_id}", response_model=CartResponse)
async def update_cart_item(
    item_id: int,
    payload: CartUpdateItemRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartResponse:
    service = CartService(db)
    return await service.update_item_quantity(current_user, item_id, payload.quantity)


@router.delete("/items/{item_id}", response_model=CartResponse)
async def remove_cart_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CartResponse:
    service = CartService(db)
    return await service.remove_item(current_user, item_id)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cart(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    service = CartService(db)
    await service.clear_cart(current_user)
