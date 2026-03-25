from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.cart import CartItem
from src.models.product import ProductStatus
from src.models.user import User
from src.repositories.cart_repository import CartRepository
from src.repositories.product_repository import ProductRepository
from src.schemas.cart import CartAddItemRequest, CartItemResponse, CartResponse


class CartService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.cart_repository = CartRepository(session)
        self.product_repository = ProductRepository(session)

    async def add_item(self, current_user: User, payload: CartAddItemRequest) -> CartResponse:
        product = await self.product_repository.get_by_id(payload.product_id)
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        if product.status != ProductStatus.active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product is inactive")
        if product.stock < payload.quantity:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient stock")

        cart = await self.cart_repository.get_or_create_cart(current_user.id)
        existing_item = await self.cart_repository.get_item_by_cart_and_product(cart.id, product.id)

        if existing_item:
            new_quantity = existing_item.quantity + payload.quantity
            if product.stock < new_quantity:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient stock")
            existing_item.quantity = new_quantity
            await self.session.flush()
        else:
            await self.cart_repository.create_item(cart.id, product.id, payload.quantity)

        await self.session.commit()
        return await self.get_cart(current_user)

    async def get_cart(self, current_user: User) -> CartResponse:
        cart = await self.cart_repository.get_or_create_cart(current_user.id)
        items = await self.cart_repository.list_items(cart.id)
        return await self._build_cart_response(cart.id, current_user.id, items)

    async def update_item_quantity(self, current_user: User, item_id: int, quantity: int) -> CartResponse:
        cart = await self.cart_repository.get_or_create_cart(current_user.id)
        item = await self.cart_repository.get_item_by_id(item_id)
        if not item or item.cart_id != cart.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

        product = await self.product_repository.get_by_id(item.product_id)
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        if product.status != ProductStatus.active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product is inactive")
        if product.stock < quantity:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient stock")

        item.quantity = quantity
        await self.session.commit()
        return await self.get_cart(current_user)

    async def remove_item(self, current_user: User, item_id: int) -> CartResponse:
        cart = await self.cart_repository.get_or_create_cart(current_user.id)
        item = await self.cart_repository.get_item_by_id(item_id)
        if not item or item.cart_id != cart.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

        await self.cart_repository.delete_item(item)
        await self.session.commit()
        return await self.get_cart(current_user)

    async def clear_cart(self, current_user: User) -> None:
        cart = await self.cart_repository.get_or_create_cart(current_user.id)
        await self.cart_repository.clear_cart(cart.id)
        await self.session.commit()

    async def _build_cart_response(
        self,
        cart_id: int,
        user_id: int,
        items: list[CartItem],
    ) -> CartResponse:
        line_items: list[CartItemResponse] = []
        total_items = 0
        total_amount = Decimal("0")

        for item in items:
            product = await self.product_repository.get_by_id(item.product_id)
            if not product:
                continue

            line_total = product.price * item.quantity
            line_items.append(
                CartItemResponse(
                    item_id=item.id,
                    product_id=product.id,
                    barcode=product.barcode,
                    internal_code=product.internal_code,
                    name=product.name,
                    price=product.price,
                    quantity=item.quantity,
                    line_total=line_total,
                )
            )
            total_items += item.quantity
            total_amount += line_total

        return CartResponse(
            cart_id=cart_id,
            user_id=user_id,
            items=line_items,
            total_items=total_items,
            total_amount=total_amount,
        )
