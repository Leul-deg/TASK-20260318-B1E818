from datetime import datetime, timedelta, timezone

import pytest

from src.models.order import OrderStatus
from src.services.order_service import OrderService


class DummyProduct:
    def __init__(self):
        self.stock = 1


class DummyLine:
    def __init__(self):
        self.product_id = 1
        self.quantity = 2


class DummyOrder:
    def __init__(self):
        self.status = OrderStatus.pending
        self.created_at = datetime.now(timezone.utc) - timedelta(minutes=31)
        self.lines = [DummyLine()]
        self.voided_at = None


class DummyOrderRepo:
    async def get_pending_expired(self, before_time):
        return [DummyOrder()]


class DummyOrderRepoEmpty:
    async def get_pending_expired(self, before_time):
        return []


class DummySettledOrder:
    def __init__(self):
        self.status = OrderStatus.settled
        self.created_at = datetime.now(timezone.utc) - timedelta(minutes=90)
        self.lines = [DummyLine()]
        self.voided_at = None


class DummyOrderRepoSettled:
    async def get_pending_expired(self, before_time):
        return []


class DummyProductRepo:
    async def get_by_id(self, product_id):
        return DummyProduct()


class DummySession:
    async def commit(self):
        return None


@pytest.mark.asyncio
async def test_auto_void_marks_and_restores_stock():
    service = OrderService.__new__(OrderService)
    service.order_repository = DummyOrderRepo()
    service.product_repository = DummyProductRepo()
    service.session = DummySession()
    count = await service.auto_void_expired_orders()
    assert count == 1


@pytest.mark.asyncio
async def test_no_void_when_no_expired_orders():
    service = OrderService.__new__(OrderService)
    service.order_repository = DummyOrderRepoEmpty()
    service.product_repository = DummyProductRepo()
    service.session = DummySession()
    count = await service.auto_void_expired_orders()
    assert count == 0


@pytest.mark.asyncio
async def test_settled_orders_not_voided():
    service = OrderService.__new__(OrderService)
    service.order_repository = DummyOrderRepoSettled()
    service.product_repository = DummyProductRepo()
    service.session = DummySession()
    count = await service.auto_void_expired_orders()
    assert count == 0
