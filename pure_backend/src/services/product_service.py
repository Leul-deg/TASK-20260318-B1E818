from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.product import Product, ProductStatus
from src.repositories.product_repository import ProductRepository
from src.schemas.product import ProductCreateRequest, ProductUpdateRequest


class ProductService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.product_repository = ProductRepository(session)

    async def create(self, payload: ProductCreateRequest) -> Product:
        existing_barcode = await self.product_repository.get_by_barcode(payload.barcode)
        if existing_barcode:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Barcode already exists")

        existing_internal = await self.product_repository.get_by_internal_code(payload.internal_code)
        if existing_internal:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Internal code already exists")

        product = Product(
            barcode=payload.barcode,
            pinyin_code=payload.pinyin_code,
            internal_code=payload.internal_code,
            name=payload.name,
            price=payload.price,
            category=payload.category,
            stock=payload.stock,
            status=payload.status,
        )
        created = await self.product_repository.create(product)
        await self.session.commit()
        await self.session.refresh(created)
        return created

    async def list_products(
        self,
        offset: int,
        limit: int,
        include_inactive: bool = False,
    ) -> tuple[list[Product], int]:
        return await self.product_repository.list_products(
            offset=offset,
            limit=limit,
            include_inactive=include_inactive,
        )

    async def get(self, product_id: int, include_inactive: bool = False) -> Product:
        product = await self.product_repository.get_by_id(product_id)
        if not product:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        if product.status == ProductStatus.inactive and not include_inactive:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
        return product

    async def update(self, product_id: int, payload: ProductUpdateRequest) -> Product:
        product = await self.get(product_id)

        if payload.barcode and payload.barcode != product.barcode:
            existing = await self.product_repository.get_by_barcode(payload.barcode)
            if existing:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Barcode already exists")
            product.barcode = payload.barcode

        if payload.internal_code and payload.internal_code != product.internal_code:
            existing = await self.product_repository.get_by_internal_code(payload.internal_code)
            if existing:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Internal code already exists")
            product.internal_code = payload.internal_code

        if payload.pinyin_code is not None:
            product.pinyin_code = payload.pinyin_code
        if payload.name is not None:
            product.name = payload.name
        if payload.price is not None:
            product.price = payload.price
        if payload.category is not None:
            product.category = payload.category
        if payload.stock is not None:
            product.stock = payload.stock
        if payload.status is not None:
            product.status = payload.status

        await self.session.commit()
        await self.session.refresh(product)
        return product

    async def soft_delete(self, product_id: int) -> None:
        product = await self.get(product_id)
        product.status = ProductStatus.inactive
        await self.session.commit()

    async def search(self, query: str) -> list[Product]:
        return await self.product_repository.search(query=query, limit=20)
