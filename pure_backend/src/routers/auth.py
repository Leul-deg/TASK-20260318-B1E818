from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import get_current_user, get_db, require_role
from src.models.user import User, UserRole
from src.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserRoleUpdateRequest,
    UserProfileUpdateRequest,
    UserProfileResponse,
)
from src.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> RegisterResponse:
    service = AuthService(db)
    user = await service.register(payload)
    return RegisterResponse(
        id=user.id,
        username=user.username,
        role=user.role,
        is_active=user.is_active,
        phone_number=user.phone_number,
        id_number=user.id_number,
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    service = AuthService(db)
    access_token, refresh_token = await service.login(
        payload.username,
        payload.password,
        ip_address=request.client.host if request.client else None,
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    service = AuthService(db)
    access_token, new_refresh_token = await service.refresh(payload.refresh_token)
    return TokenResponse(access_token=access_token, refresh_token=new_refresh_token)


@router.get("/me", response_model=UserProfileResponse)
async def me(
    current_user: User = Depends(
        require_role(
            [
                UserRole.admin.value,
                UserRole.store_manager.value,
                UserRole.cashier.value,
                UserRole.project_applicant.value,
                UserRole.reviewer.value,
            ]
        )
    ),
) -> UserProfileResponse:
    return UserProfileResponse(
        id=current_user.id,
        username=current_user.username,
        role=current_user.role,
        is_active=current_user.is_active,
        is_locked=current_user.is_locked,
        phone_number=current_user.phone_number,
        id_number=current_user.id_number,
    )


@router.put("/me", response_model=UserProfileResponse)
async def update_me(
    payload: UserProfileUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserProfileResponse:
    service = AuthService(db)
    updated = await service.update_current_user_profile(
        current_user=current_user,
        phone_number=payload.phone_number,
        id_number=payload.id_number,
        ip_address=request.client.host if request.client else None,
    )
    return UserProfileResponse(
        id=updated.id,
        username=updated.username,
        role=updated.role,
        is_active=updated.is_active,
        is_locked=updated.is_locked,
        phone_number=updated.phone_number,
        id_number=updated.id_number,
    )


@router.put("/users/{user_id}/role", response_model=UserProfileResponse)
async def change_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.admin.value])),
) -> UserProfileResponse:
    service = AuthService(db)
    updated = await service.change_user_role(
        target_user_id=user_id,
        new_role=payload.role,
        current_user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return UserProfileResponse(
        id=updated.id,
        username=updated.username,
        role=updated.role,
        is_active=updated.is_active,
        is_locked=updated.is_locked,
        phone_number=updated.phone_number,
        id_number=updated.id_number,
    )
