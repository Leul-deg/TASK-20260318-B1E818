from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException

from src.models.order import OrderStatus
from src.services.after_sales_service import AfterSalesService


class DummyOrderLine:
    def __init__(self):
        self.id = 1
        self.product_id = 1
        self.quantity = 2
        self.unit_price = Decimal("50")
        self.line_total = Decimal("90")


class DummyOrder:
    def __init__(self, settled_days_ago=8, total=Decimal("90")):
        self.id = 1
        self.user_id = 1
        self.status = OrderStatus.settled
        self.settled_at = datetime.now(timezone.utc) - timedelta(days=settled_days_ago)
        self.grand_total = total
        self.lines = [DummyOrderLine()]


class DummyRepo:
    def __init__(self):
        self.created_orders = 0
        self.existing = None

    async def get_by_idempotency_key(self, key):
        return self.existing

    async def create_order(self, order):
        order.id = 1
        self.created_orders += 1
        return order

    async def create_line(self, line):
        return line

    async def get_by_id(self, id, user_id=None):
        return type("AS", (), {"id": id})

    async def list_for_original_order(self, original_order_id):
        return []


class DummySession:
    async def commit(self):
        return None


class DummyAudit:
    async def log_action(self, **kwargs):
        return None


@pytest.mark.asyncio
async def test_refund_window_validation():
    service = AfterSalesService.__new__(AfterSalesService)
    service.repository = DummyRepo()
    service.session = DummySession()
    service.product_repository = None
    service.audit_service = DummyAudit()

    async def _get_order(order_id):
        return DummyOrder(settled_days_ago=8)

    service._get_order = _get_order
    service._money = lambda v: Decimal(v).quantize(Decimal("0.01"))
    service._ensure_order_access = lambda order, user: None

    payload = type(
        "P",
        (),
        {
            "original_order_id": 1,
            "type": "return",
            "reason": "r",
            "lines": [type("L", (), {"original_order_line_id": 1, "quantity": 1})],
        },
    )
    with pytest.raises(HTTPException) as exc:
        await service.create_request(payload, "k", type("U", (), {"id": 1, "role": "admin"}))
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_refund_within_7_day_window_allowed():
    service = AfterSalesService.__new__(AfterSalesService)
    service.repository = DummyRepo()
    service.session = DummySession()
    service.product_repository = None
    service.audit_service = DummyAudit()

    async def _get_order(order_id):
        return DummyOrder(settled_days_ago=2)

    service._get_order = _get_order
    service._money = lambda v: Decimal(v).quantize(Decimal("0.01"))
    service._ensure_order_access = lambda order, user: None

    payload = type("P", (), {"original_order_id": 1, "type": "return", "reason": "ok", "lines": [type("L", (), {"original_order_line_id": 1, "quantity": 1})]})
    payload.type = type("T", (), {"value": "return"})()
    out = await service.create_request(payload, "k2", type("U", (), {"id": 1, "role": "admin"}))
    assert out is not None


@pytest.mark.asyncio
async def test_refund_amount_exceeds_order_total():
    service = AfterSalesService.__new__(AfterSalesService)
    service.repository = DummyRepo()
    service.session = DummySession()
    service.product_repository = None
    service.audit_service = DummyAudit()

    async def _get_order(order_id):
        return DummyOrder(settled_days_ago=2, total=Decimal("10"))

    service._get_order = _get_order
    service._money = lambda v: Decimal(v).quantize(Decimal("0.01"))
    service._ensure_order_access = lambda order, user: None

    payload = type("P", (), {"original_order_id": 1, "type": "return", "reason": "bad", "lines": [type("L", (), {"original_order_line_id": 1, "quantity": 2})]})
    payload.type = type("T", (), {"value": "return"})()
    with pytest.raises(HTTPException) as exc:
        await service.create_request(payload, "k3", type("U", (), {"id": 1, "role": "admin"}))
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_idempotency_returns_existing_record():
    repo = DummyRepo()
    existing = type("AS", (), {"id": 99, "original_order_id": 1})
    repo.existing = existing

    service = AfterSalesService.__new__(AfterSalesService)
    service.repository = repo
    service.session = DummySession()
    service.product_repository = None
    service.audit_service = DummyAudit()

    async def _get_order(order_id):
        return DummyOrder(settled_days_ago=2)

    service._get_order = _get_order

    payload = type("P", (), {"original_order_id": 1, "type": type("T", (), {"value": "return"})(), "reason": "x", "lines": []})
    out = await service.create_request(payload, "same-key", type("U", (), {"id": 1, "role": "admin"}))
    assert out.id == 99
    assert repo.created_orders == 0
