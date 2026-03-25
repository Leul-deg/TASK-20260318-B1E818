from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.cart import Cart, CartItem


class CartRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create_cart(self, user_id: int) -> Cart:
        stmt = select(Cart).where(Cart.user_id == user_id)
        result = await self.session.execute(stmt)
        cart = result.scalar_one_or_none()
        if cart:
            return cart

        cart = Cart(user_id=user_id)
        self.session.add(cart)
        await self.session.flush()
        return cart

    async def get_cart_by_user_id(self, user_id: int) -> Cart | None:
        stmt = select(Cart).where(Cart.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_item_by_id(self, item_id: int) -> CartItem | None:
        stmt = select(CartItem).where(CartItem.id == item_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_item_by_cart_and_product(self, cart_id: int, product_id: int) -> CartItem | None:
        stmt = select(CartItem).where(CartItem.cart_id == cart_id, CartItem.product_id == product_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_item(self, cart_id: int, product_id: int, quantity: int) -> CartItem:
        item = CartItem(cart_id=cart_id, product_id=product_id, quantity=quantity)
        self.session.add(item)
        await self.session.flush()
        return item

    async def delete_item(self, item: CartItem) -> None:
        await self.session.delete(item)
        await self.session.flush()

    async def clear_cart(self, cart_id: int) -> None:
        stmt = delete(CartItem).where(CartItem.cart_id == cart_id)
        await self.session.execute(stmt)
        await self.session.flush()

    async def list_items(self, cart_id: int) -> list[CartItem]:
        stmt = select(CartItem).where(CartItem.cart_id == cart_id).order_by(CartItem.id.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
