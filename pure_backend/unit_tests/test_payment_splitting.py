from decimal import Decimal

import pytest
from fastapi import HTTPException

from src.models.order import OrderStatus
from src.services.order_service import OrderService


class DummyOrder:
    def __init__(self, status=OrderStatus.pending):
        self.id = 1
        self.status = status
        self.grand_total = Decimal("100.00")
        self.settled_at = None


class DummyPaymentRepo:
    def __init__(self):
        self.total = Decimal("0")

    async def create_payment(self, payment):
        self.total += payment.amount
        payment.id = 1
        return payment

    async def sum_paid_for_order(self, order_id):
        return self.total

    async def list_by_order_id(self, order_id):
        return []


class DummySession:
    async def commit(self):
        return None

    async def refresh(self, obj):
        return None


class DummyAudit:
    async def log_action(self, **kwargs):
        return None


@pytest.mark.asyncio
async def test_split_payments_settle_order():
    service = OrderService.__new__(OrderService)
    order = DummyOrder()
    service.payment_repository = DummyPaymentRepo()
    service.session = DummySession()

    async def get_order(order_id, current_user):
        return order

    service.get_order = get_order
    service._money = lambda v: Decimal(v).quantize(Decimal("0.01"))
    service.audit_service = DummyAudit()

    user = type("U", (), {"id": 1})
    _, total, remaining, status = await service.add_payment(1, user, "cash", Decimal("40"), None)
    assert total == Decimal("40.00")
    assert remaining == Decimal("60.00")
    assert status == "pending"

    _, total, remaining, status = await service.add_payment(1, user, "bank_card", Decimal("60"), None)
    assert total == Decimal("100.00")
    assert remaining == Decimal("0.00")
    assert status == "settled"


@pytest.mark.asyncio
async def test_overpayment_rejected():
    service = OrderService.__new__(OrderService)
    order = DummyOrder()
    service.payment_repository = DummyPaymentRepo()
    service.session = DummySession()
    async def get_order(order_id, current_user):
        return order

    service.get_order = get_order
    service._money = lambda v: Decimal(v).quantize(Decimal("0.01"))
    service.audit_service = DummyAudit()

    user = type("U", (), {"id": 1})
    with pytest.raises(HTTPException) as exc:
        await service.add_payment(1, user, "cash", Decimal("150"), None)
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_cannot_pay_voided_order():
    service = OrderService.__new__(OrderService)
    order = DummyOrder(status=OrderStatus.voided)
    service.payment_repository = DummyPaymentRepo()
    service.session = DummySession()
    async def get_order(order_id, current_user):
        return order

    service.get_order = get_order
    service._money = lambda v: Decimal(v).quantize(Decimal("0.01"))
    service.audit_service = DummyAudit()

    user = type("U", (), {"id": 1})
    with pytest.raises(HTTPException) as exc:
        await service.add_payment(1, user, "cash", Decimal("10"), None)
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_cannot_pay_settled_order():
    service = OrderService.__new__(OrderService)
    order = DummyOrder(status=OrderStatus.settled)
    service.payment_repository = DummyPaymentRepo()
    service.session = DummySession()
    async def get_order(order_id, current_user):
        return order

    service.get_order = get_order
    service._money = lambda v: Decimal(v).quantize(Decimal("0.01"))
    service.audit_service = DummyAudit()

    user = type("U", (), {"id": 1})
    with pytest.raises(HTTPException) as exc:
        await service.add_payment(1, user, "cash", Decimal("10"), None)
    assert exc.value.status_code == 400
