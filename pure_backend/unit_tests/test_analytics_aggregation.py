from datetime import date

import pytest

from src.services.analytics_service import AnalyticsService


class DummyRepo:
    def __init__(self, settled_count, total_orders, payment_revenue, active_users, disputes):
        self.stats = {
            "settled_count": settled_count,
            "total_orders": total_orders,
            "payment_revenue": payment_revenue,
            "order_revenue": payment_revenue,
        }
        self.active = active_users
        self.disputes = disputes

    async def get_order_stats_for_date(self, start, end):
        return self.stats

    async def get_active_users_for_date(self, start, end):
        return self.active

    async def get_dispute_count_for_date(self, start, end):
        return self.disputes


@pytest.mark.asyncio
async def test_transaction_volume_counts_settled_only():
    service = AnalyticsService.__new__(AnalyticsService)
    service.repository = DummyRepo(settled_count=3, total_orders=5, payment_revenue=120.0, active_users=2, disputes=1)
    out = await service.daily_metrics(date.today())
    assert out["transaction_volume"] == 3


@pytest.mark.asyncio
async def test_voided_orders_not_counted_in_transaction_volume():
    service = AnalyticsService.__new__(AnalyticsService)
    service.repository = DummyRepo(settled_count=1, total_orders=4, payment_revenue=50.0, active_users=1, disputes=0)
    out = await service.daily_metrics(date.today())
    assert out["transaction_volume"] == 1


@pytest.mark.asyncio
async def test_conversion_rate_formula():
    service = AnalyticsService.__new__(AnalyticsService)
    service.repository = DummyRepo(settled_count=2, total_orders=5, payment_revenue=40.0, active_users=1, disputes=0)
    out = await service.daily_metrics(date.today())
    assert out["conversion_rate"] == 40.0


@pytest.mark.asyncio
async def test_dispute_rate_formula():
    service = AnalyticsService.__new__(AnalyticsService)
    service.repository = DummyRepo(settled_count=4, total_orders=8, payment_revenue=100.0, active_users=2, disputes=1)
    out = await service.daily_metrics(date.today())
    assert out["dispute_rate"] == 25.0
