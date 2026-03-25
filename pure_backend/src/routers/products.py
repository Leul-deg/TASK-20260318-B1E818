from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db, require_role
from src.models.user import User, UserRole
from src.schemas.product import (
    ProductCreateRequest,
    ProductListResponse,
    ProductResponse,
    ProductUpdateRequest,
)
from src.services.product_service import ProductService

router = APIRouter(prefix="/api/products", tags=["products"])


def _to_product_response(product) -> ProductResponse:
    return ProductResponse(
        id=product.id,
        barcode=product.barcode,
        pinyin_code=product.pinyin_code,
        internal_code=product.internal_code,
        name=product.name,
        price=product.price,
        category=product.category,
        stock=product.stock,
        status=product.status,
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value, UserRole.store_manager.value])),
) -> ProductResponse:
    service = ProductService(db)
    product = await service.create(payload)
    return _to_product_response(product)


@router.get("/search", response_model=list[ProductResponse])
async def quick_search_products(
    q: str = Query(min_length=1),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ProductResponse]:
    service = ProductService(db)
    products = await service.search(q)
    return [_to_product_response(product) for product in products]


@router.get("", response_model=ProductListResponse)
async def list_products(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    include_inactive: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProductListResponse:
    if include_inactive and current_user.role not in {UserRole.admin, UserRole.store_manager}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin/store_manager can include inactive products",
        )

    service = ProductService(db)
    products, total = await service.list_products(
        offset=offset,
        limit=limit,
        include_inactive=include_inactive,
    )
    return ProductListResponse(
        items=[_to_product_response(product) for product in products],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{id}", response_model=ProductResponse)
async def get_product(
    id: int,
    include_inactive: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProductResponse:
    if include_inactive and current_user.role not in {UserRole.admin, UserRole.store_manager}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin/store_manager can include inactive products",
        )

    service = ProductService(db)
    product = await service.get(id, include_inactive=include_inactive)
    return _to_product_response(product)


@router.put("/{id}", response_model=ProductResponse)
async def update_product(
    id: int,
    payload: ProductUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value, UserRole.store_manager.value])),
) -> ProductResponse:
    service = ProductService(db)
    product = await service.update(id, payload)
    return _to_product_response(product)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def soft_delete_product(
    id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role([UserRole.admin.value])),
) -> None:
    service = ProductService(db)
    await service.soft_delete(id)
