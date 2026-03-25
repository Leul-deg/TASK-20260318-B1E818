from datetime import datetime, timedelta, timezone
from decimal import Decimal

from src.models.promotion import PromotionRule, PromotionType
from src.services.promotion_service import PromotionService


def _rule(rule_id: int, name: str, ptype: PromotionType, conditions: dict, priority: int = 1):
    return PromotionRule(
        id=rule_id,
        name=name,
        type=ptype,
        conditions=conditions,
        discount_value=Decimal("0"),
        is_active=True,
        priority=priority,
        start_date=None,
        end_date=None,
        created_at=datetime.now(timezone.utc),
    )


def test_spend_and_save_applies_when_threshold_met():
    service = PromotionService(
        promotion_rules=[
            _rule(1, "Spend200Save30", PromotionType.spend_and_save, {"spend_threshold": 200, "save_amount": 30})
        ]
    )
    result = service.apply_promotions([
        {"product_id": 1, "quantity": 5, "unit_price": "50"},
    ])
    assert result["total_discount"] == 30.0


def test_spend_and_save_no_discount_below_threshold():
    service = PromotionService(
        promotion_rules=[
            _rule(101, "Spend200Save30", PromotionType.spend_and_save, {"spend_threshold": 200, "save_amount": 30})
        ]
    )
    result = service.apply_promotions([{"product_id": 1, "quantity": 1, "unit_price": "50"}])
    assert result["total_discount"] == 0.0


def test_buy_and_get_free_discount():
    service = PromotionService(
        promotion_rules=[
            _rule(2, "Buy2Get1", PromotionType.buy_and_get_free, {"product_id": 10, "buy_qty": 2, "free_qty": 1})
        ]
    )
    result = service.apply_promotions([
        {"product_id": 10, "quantity": 5, "unit_price": "20"},
    ])
    assert result["total_discount"] == 40.0


def test_buy_and_get_free_no_free_items_below_buy_qty():
    service = PromotionService(
        promotion_rules=[
            _rule(102, "Buy2Get1", PromotionType.buy_and_get_free, {"product_id": 10, "buy_qty": 2, "free_qty": 1})
        ]
    )
    result = service.apply_promotions([{"product_id": 10, "quantity": 1, "unit_price": "20"}])
    assert result["total_discount"] == 0.0


def test_tiered_pricing_discount():
    service = PromotionService(
        promotion_rules=[
            _rule(
                3,
                "Tiered",
                PromotionType.tiered_pricing,
                {"product_id": 11, "tiers": [{"min_qty": 5, "unit_price": "8.5"}]},
            )
        ]
    )
    result = service.apply_promotions([
        {"product_id": 11, "quantity": 6, "unit_price": "10"},
    ])
    assert result["total_discount"] == 9.0


def test_tiered_pricing_no_discount_below_first_tier():
    service = PromotionService(
        promotion_rules=[
            _rule(103, "Tiered", PromotionType.tiered_pricing, {"product_id": 11, "tiers": [{"min_qty": 5, "unit_price": "8.5"}]})
        ]
    )
    result = service.apply_promotions([{"product_id": 11, "quantity": 2, "unit_price": "10"}])
    assert result["total_discount"] == 0.0


def test_purchase_limit_caps_quantity_with_discount():
    service = PromotionService(
        promotion_rules=[
            _rule(4, "Limit", PromotionType.purchase_limit, {"product_id": 20, "max_qty": 2})
        ]
    )
    result = service.apply_promotions([
        {"product_id": 20, "quantity": 5, "unit_price": "7"},
    ])
    line = result["line_discounts"][0]
    assert line["effective_quantity"] == 2
    assert line["removed_quantity"] == 3
    assert line["discount"] == 21.0


def test_purchase_limit_no_removal_when_within_limit():
    service = PromotionService(
        promotion_rules=[
            _rule(104, "Limit", PromotionType.purchase_limit, {"product_id": 20, "max_qty": 5})
        ]
    )
    result = service.apply_promotions([{"product_id": 20, "quantity": 5, "unit_price": "7"}])
    line = result["line_discounts"][0]
    assert line["removed_quantity"] == 0
    assert line["discount"] == 0.0


def test_priority_tiebreaker_on_equal_discount():
    service = PromotionService(
        promotion_rules=[
            _rule(10, "LowPriority", PromotionType.buy_and_get_free, {"product_id": 1, "buy_qty": 2, "free_qty": 1}, priority=5),
            _rule(11, "HighPriority", PromotionType.buy_and_get_free, {"product_id": 1, "buy_qty": 2, "free_qty": 1}, priority=1),
        ]
    )
    result = service.apply_promotions([{"product_id": 1, "quantity": 3, "unit_price": "10"}])
    assert result["line_discounts"][0]["applied_promotion_id"] == 11


def test_inactive_or_expired_rules_are_ignored():
    active = _rule(1, "active", PromotionType.spend_and_save, {"spend_threshold": 50, "save_amount": 5})
    expired = _rule(2, "expired", PromotionType.spend_and_save, {"spend_threshold": 50, "save_amount": 100})
    expired.end_date = datetime.now(timezone.utc) - timedelta(days=1)
    service = PromotionService(promotion_rules=[active, expired])
    result = service.apply_promotions([{"product_id": 1, "quantity": 10, "unit_price": "10"}])
    assert result["total_discount"] == 5.0
