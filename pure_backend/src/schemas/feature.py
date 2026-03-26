from datetime import datetime

from pydantic import BaseModel, Field

from src.models.feature import FeatureCalculationType


class FeatureDefinitionCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    calculation_type: FeatureCalculationType
    parameters: dict
    ttl_seconds: int = Field(gt=0)


class FeatureDefinitionUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    calculation_type: FeatureCalculationType | None = None
    parameters: dict | None = None
    ttl_seconds: int | None = Field(default=None, gt=0)


class FeatureDefinitionResponse(BaseModel):
    id: int
    name: str
    description: str | None
    calculation_type: FeatureCalculationType
    parameters: dict
    ttl_seconds: int
    created_at: datetime


class FeatureDefinitionListResponse(BaseModel):
    items: list[FeatureDefinitionResponse]
    total: int
    offset: int
    limit: int


class FeatureValueResponse(BaseModel):
    id: int
    feature_id: int
    entity_type: str
    entity_id: str
    value: dict
    calculated_at: datetime
    expires_at: datetime
    lineage: dict | None
    status: str
    needs_recalculation: bool


class FeatureVerifyResponse(BaseModel):
    stored_value: dict | None
    recalculated_value: dict
    consistent: bool
    stored_layer: str
