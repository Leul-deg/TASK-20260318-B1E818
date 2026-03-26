from pydantic import BaseModel, Field, field_validator

from src.models.user import UserRole


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.project_applicant
    phone_number: str | None = Field(default=None, max_length=50)
    id_number: str | None = Field(default=None, max_length=100)

    @field_validator("role")
    @classmethod
    def validate_self_registration_role(cls, role: UserRole) -> UserRole:
        if role == UserRole.admin:
            raise ValueError("Admin accounts cannot be self-registered")
        return role


class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserProfileResponse(BaseModel):
    id: int
    username: str
    role: UserRole
    is_active: bool
    is_locked: bool
    phone_number: str | None = None
    id_number: str | None = None


class UserProfileUpdateRequest(BaseModel):
    phone_number: str | None = Field(default=None, max_length=50)
    id_number: str | None = Field(default=None, max_length=100)


class UserRoleUpdateRequest(BaseModel):
    role: UserRole


class RegisterResponse(BaseModel):
    id: int
    username: str
    role: UserRole
    is_active: bool
    phone_number: str | None = None
    id_number: str | None = None
