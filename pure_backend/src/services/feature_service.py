import hashlib
import json
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.feature import FeatureDefinition
from src.models.user import User, UserRole
from src.repositories.feature_repository import FeatureRepository
from src.schemas.feature import FeatureDefinitionCreateRequest, FeatureDefinitionUpdateRequest


class FeatureService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = FeatureRepository(session)

    async def create_definition(self, payload: FeatureDefinitionCreateRequest, current_user: User) -> FeatureDefinition:
        self._require_admin(current_user)
        existing = await self.repository.get_definition_by_name(payload.name)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Feature name already exists")

        item = FeatureDefinition(
            name=payload.name,
            description=payload.description,
            calculation_type=payload.calculation_type,
            parameters=payload.parameters,
            ttl_seconds=payload.ttl_seconds,
        )
        await self.repository.create_definition(item)
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def list_definitions(self, current_user: User, offset: int, limit: int):
        self._require_admin(current_user)
        return await self.repository.list_definitions(offset, limit)

    async def get_definition(self, feature_id: int, current_user: User) -> FeatureDefinition:
        self._require_admin(current_user)
        item = await self.repository.get_definition_by_id(feature_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feature definition not found")
        return item

    async def update_definition(
        self,
        feature_id: int,
        payload: FeatureDefinitionUpdateRequest,
        current_user: User,
    ) -> FeatureDefinition:
        item = await self.get_definition(feature_id, current_user)
        if payload.name is not None and payload.name != item.name:
            existing = await self.repository.get_definition_by_name(payload.name)
            if existing:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Feature name already exists")
            item.name = payload.name
        if payload.description is not None:
            item.description = payload.description
        if payload.calculation_type is not None:
            item.calculation_type = payload.calculation_type
        if payload.parameters is not None:
            item.parameters = payload.parameters
        if payload.ttl_seconds is not None:
            item.ttl_seconds = payload.ttl_seconds
        await self.session.commit()
        await self.session.refresh(item)
        return item

    async def delete_definition(self, feature_id: int, current_user: User) -> None:
        item = await self.get_definition(feature_id, current_user)
        await self.repository.delete_definition(item)
        await self.session.commit()

    async def get_feature_value(
        self,
        feature_id: int,
        entity_type: str,
        entity_id: str,
        current_user: User,
    ) -> dict:
        _ = current_user
        feature = await self.repository.get_definition_by_id(feature_id)
        if not feature:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feature definition not found")

        value = await self.repository.get_latest_value(feature_id, entity_type, entity_id)
        if not value:
            get_cold_value = getattr(self.repository, "get_cold_value", None)
            cold_value = await get_cold_value(feature_id, entity_type, entity_id) if callable(get_cold_value) else None
            recalculated = self._recalculate(feature, entity_type, entity_id)
            now = datetime.now(timezone.utc)
            expires_at = now + timedelta(seconds=feature.ttl_seconds)
            stored = await self.repository.upsert_value(
                feature_id,
                entity_type,
                entity_id,
                recalculated,
                now,
                expires_at,
                lineage={
                    "source": "recalculated",
                    "had_cold_history": cold_value is not None,
                },
            )
            await self.session.commit()
            return {
                "id": stored.id,
                "feature_id": stored.feature_id,
                "entity_type": stored.entity_type,
                "entity_id": stored.entity_id,
                "value": stored.value,
                "calculated_at": stored.calculated_at,
                "expires_at": stored.expires_at,
                "lineage": stored.lineage,
                "status": "hot",
                "needs_recalculation": False,
            }

        now = datetime.now(timezone.utc)
        is_hot = value.expires_at > now
        if not is_hot:
            archive_to_cold = getattr(self.repository, "archive_to_cold", None)
            delete_hot_value = getattr(self.repository, "delete_hot_value", None)
            if not callable(archive_to_cold) or not callable(delete_hot_value):
                return {
                    "id": value.id,
                    "feature_id": value.feature_id,
                    "entity_type": value.entity_type,
                    "entity_id": value.entity_id,
                    "value": value.value,
                    "calculated_at": value.calculated_at,
                    "expires_at": value.expires_at,
                    "lineage": value.lineage,
                    "status": "cold",
                    "needs_recalculation": True,
                }

            await archive_to_cold(value, now)
            await delete_hot_value(value)

            recalculated = self._recalculate(feature, entity_type, entity_id)
            expires_at = now + timedelta(seconds=feature.ttl_seconds)
            stored = await self.repository.upsert_value(
                feature_id,
                entity_type,
                entity_id,
                recalculated,
                now,
                expires_at,
                lineage={"source": "recalculated_from_cold"},
            )
            await self.session.commit()
            return {
                "id": stored.id,
                "feature_id": stored.feature_id,
                "entity_type": stored.entity_type,
                "entity_id": stored.entity_id,
                "value": stored.value,
                "calculated_at": stored.calculated_at,
                "expires_at": stored.expires_at,
                "lineage": stored.lineage,
                "status": "recalculated_from_cold",
                "needs_recalculation": False,
            }

        return {
            "id": value.id,
            "feature_id": value.feature_id,
            "entity_type": value.entity_type,
            "entity_id": value.entity_id,
            "value": value.value,
            "calculated_at": value.calculated_at,
            "expires_at": value.expires_at,
            "lineage": value.lineage,
            "status": "hot" if is_hot else "cold",
            "needs_recalculation": not is_hot,
        }

    async def verify_feature(self, feature_id: int, current_user: User, entity_type: str = "user", entity_id: str = "0") -> dict:
        _ = current_user
        feature = await self.repository.get_definition_by_id(feature_id)
        if not feature:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feature definition not found")

        hot_stored = await self.repository.get_latest_value(feature_id, entity_type, entity_id)
        get_cold_value = getattr(self.repository, "get_cold_value", None)
        cold_stored = await get_cold_value(feature_id, entity_type, entity_id) if callable(get_cold_value) else None
        recalculated = self._recalculate(feature, entity_type, entity_id)
        if hot_stored:
            stored_value = hot_stored.value
            stored_layer = "hot"
        elif cold_stored:
            stored_value = cold_stored.value
            stored_layer = "cold"
        else:
            stored_value = None
            stored_layer = "none"
        return {
            "stored_value": stored_value,
            "recalculated_value": recalculated,
            "consistent": stored_value == recalculated,
            "stored_layer": stored_layer,
        }

    def _recalculate(self, feature: FeatureDefinition, entity_type: str, entity_id: str) -> dict:
        params_hash = hashlib.sha256(
            json.dumps(feature.parameters, sort_keys=True).encode("utf-8")
        ).hexdigest()[:10]
        return {
            "feature": feature.name,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "calculation_type": feature.calculation_type.value,
            "parameters_hash": params_hash,
        }

    def _require_admin(self, current_user: User) -> None:
        if current_user.role != UserRole.admin:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")
