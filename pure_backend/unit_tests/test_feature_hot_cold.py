from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from src.models.feature import FeatureCalculationType, FeatureDefinition
from src.services.feature_service import FeatureService


class DummyValue:
    def __init__(self, expires_at):
        self.id = 1
        self.feature_id = 1
        self.entity_type = "user"
        self.entity_id = "1"
        self.value = {"x": 1}
        self.calculated_at = datetime.now(timezone.utc)
        self.expires_at = expires_at
        self.lineage = None


class DummyRepo:
    def __init__(self, value=None):
        self.value = value
        self.upserted = None

    async def get_definition_by_id(self, feature_id):
        return FeatureDefinition(
            id=1,
            name="f",
            description="d",
            calculation_type=FeatureCalculationType.frequency,
            parameters={"k": 1},
            ttl_seconds=60,
            created_at=datetime.now(timezone.utc),
        )

    async def get_latest_value(self, feature_id, entity_type, entity_id):
        return self.value

    async def upsert_value(self, *args, **kwargs):
        class Stored:
            id = 2
            feature_id = 1
            entity_type = "user"
            entity_id = "1"
            value = {"x": 2}
            calculated_at = datetime.now(timezone.utc)
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=60)
            lineage = {"source": "recalculated"}

        self.upserted = Stored()
        return self.upserted


class DummySession:
    async def commit(self):
        return None


@pytest.mark.asyncio
async def test_hot_value_classification():
    service = FeatureService.__new__(FeatureService)
    service.session = DummySession()
    service.repository = DummyRepo(DummyValue(datetime.now(timezone.utc) + timedelta(seconds=10)))
    out = await service.get_feature_value(1, "user", "1", current_user=object())
    assert out["status"] == "hot"
    assert out["needs_recalculation"] is False


@pytest.mark.asyncio
async def test_cold_value_classification():
    service = FeatureService.__new__(FeatureService)
    service.session = DummySession()
    service.repository = DummyRepo(DummyValue(datetime.now(timezone.utc) - timedelta(seconds=10)))
    out = await service.get_feature_value(1, "user", "1", current_user=object())
    assert out["status"] == "cold"
    assert out["needs_recalculation"] is True


@pytest.mark.asyncio
async def test_ttl_sets_expires_at_on_create():
    service = FeatureService.__new__(FeatureService)
    service.session = DummySession()
    repo = DummyRepo(None)
    service.repository = repo
    out = await service.get_feature_value(1, "user", "1", current_user=object())
    assert out["status"] == "hot"
    assert out["expires_at"] > out["calculated_at"]
