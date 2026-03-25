from datetime import datetime

from pydantic import BaseModel, Field


class OperationConfigUpdateRequest(BaseModel):
    value: dict
    rollout_percentage: int = Field(default=100, ge=0, le=100)


class OperationConfigResponse(BaseModel):
    id: int
    key: str
    value: dict
    rollout_percentage: int
    previous_value: dict | None
    previous_rollout_percentage: int | None
    updated_by: int | None
    updated_at: datetime


class OperationConfigListResponse(BaseModel):
    items: list[OperationConfigResponse]
    total: int
    offset: int
    limit: int
