from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.product import Product, ProductStatus


class ProductRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, product: Product) -> Product:
        self.session.add(product)
        await self.session.flush()
        return product

    async def get_by_id(self, product_id: int) -> Product | None:
        stmt = select(Product).where(Product.id == product_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_barcode(self, barcode: str) -> Product | None:
        stmt = select(Product).where(Product.barcode == barcode)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_internal_code(self, internal_code: str) -> Product | None:
        stmt = select(Product).where(Product.internal_code == internal_code)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_products(
        self,
        offset: int,
        limit: int,
        include_inactive: bool = False,
    ) -> tuple[list[Product], int]:
        list_stmt = select(Product)
        count_stmt = select(func.count(Product.id))

        if not include_inactive:
            list_stmt = list_stmt.where(Product.status == ProductStatus.active)
            count_stmt = count_stmt.where(Product.status == ProductStatus.active)

        list_stmt = list_stmt.order_by(Product.id.desc()).offset(offset).limit(limit)

        items_result = await self.session.execute(list_stmt)
        total_result = await self.session.execute(count_stmt)

        items = list(items_result.scalars().all())
        total = int(total_result.scalar_one())
        return items, total

    async def search(self, query: str, limit: int = 20) -> list[Product]:
        lookup = f"%{query}%"
        stmt = (
            select(Product)
            .where(
                or_(
                    Product.barcode.ilike(lookup),
                    Product.pinyin_code.ilike(lookup),
                    Product.internal_code.ilike(lookup),
                    Product.name.ilike(lookup),
                )
            )
            .where(Product.status == ProductStatus.active)
            .order_by(Product.id.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
