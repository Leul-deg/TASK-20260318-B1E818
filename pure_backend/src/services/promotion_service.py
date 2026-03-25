from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.promotion import PromotionRule, PromotionType
from src.repositories.promotion_repository import PromotionRepository
from src.schemas.promotion import PromotionRuleCreateRequest, PromotionRuleUpdateRequest


@dataclass
class PromotionLine:
    line_index: int
    product_id: int
    quantity: int
    unit_price: Decimal

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * Decimal(self.quantity)


class PromotionService:
    def __init__(
        self,
        session: AsyncSession | None = None,
        promotion_rules: list[PromotionRule] | None = None,
    ) -> None:
        self.session = session
        self.repository = PromotionRepository(session) if session else None
        self.promotion_rules = promotion_rules or []

    async def create(self, payload: PromotionRuleCreateRequest) -> PromotionRule:
        session = self._require_session()
        repository = self._require_repository()

        rule = PromotionRule(
            name=payload.name,
            type=payload.type,
            conditions=payload.conditions,
            discount_value=payload.discount_value,
            is_active=payload.is_active,
            priority=payload.priority,
            start_date=payload.start_date,
            end_date=payload.end_date,
        )
        created = await repository.create(rule)
        await session.commit()
        await session.refresh(created)
        return created

    async def list_rules(self, offset: int, limit: int) -> tuple[list[PromotionRule], int]:
        repository = self._require_repository()
        return await repository.list_rules(offset=offset, limit=limit)

    async def get(self, rule_id: int) -> PromotionRule:
        repository = self._require_repository()
        rule = await repository.get_by_id(rule_id)
        if not rule:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Promotion rule not found")
        return rule

    async def update(self, rule_id: int, payload: PromotionRuleUpdateRequest) -> PromotionRule:
        session = self._require_session()
        rule = await self.get(rule_id)

        if payload.name is not None:
            rule.name = payload.name
        if payload.type is not None:
            rule.type = payload.type
        if payload.conditions is not None:
            rule.conditions = payload.conditions
        if payload.discount_value is not None:
            rule.discount_value = payload.discount_value
        if payload.is_active is not None:
            rule.is_active = payload.is_active
        if payload.priority is not None:
            rule.priority = payload.priority
        if payload.start_date is not None:
            rule.start_date = payload.start_date
        if payload.end_date is not None:
            rule.end_date = payload.end_date

        await session.commit()
        await session.refresh(rule)
        return rule

    async def delete(self, rule_id: int) -> None:
        session = self._require_session()
        rule = await self.get(rule_id)
        await session.delete(rule)
        await session.commit()

    async def evaluate_order_promotions(self, order_lines: list[dict[str, Any]]) -> dict[str, Any]:
        repository = self._require_repository()
        active_rules = await repository.get_active_rules()
        return self.apply_promotions(order_lines, promotion_rules=active_rules)

    @staticmethod
    async def evaluate_order_promotions_with_db(
        db: AsyncSession,
        order_lines: list[dict[str, Any]],
    ) -> dict[str, Any]:
        service = PromotionService(session=db)
        return await service.evaluate_order_promotions(order_lines)

    def apply_promotions(
        self,
        order_lines: list[dict[str, Any]],
        promotion_rules: list[PromotionRule] | None = None,
    ) -> dict[str, Any]:
        lines = self._normalize_lines(order_lines)
        if not lines:
            return {
                "order_subtotal": 0.0,
                "total_discount": 0.0,
                "total_after_discount": 0.0,
                "applied_promotions": [],
                "line_discounts": [],
            }

        selected_rules = promotion_rules if promotion_rules is not None else self.promotion_rules
        active_rules = self._active_rules(selected_rules)
        best_per_line: dict[int, dict[str, Any]] = {}

        for rule in active_rules:
            line_discounts = self._evaluate_rule(rule, lines)
            for line_index, candidate in line_discounts.items():
                current = best_per_line.get(line_index)
                if self._is_better_candidate(candidate, current):
                    best_per_line[line_index] = candidate

        applied_promotions: dict[int, dict[str, Any]] = {}
        line_breakdown: list[dict[str, Any]] = []

        subtotal = sum((line.line_total for line in lines), Decimal("0"))
        total_discount = Decimal("0")

        for line in lines:
            chosen = best_per_line.get(line.line_index)
            applied_id = int(chosen["promotion_id"]) if chosen else None
            discount = self._money(chosen["discount"] if chosen else Decimal("0"))
            line_total = self._money(line.line_total)
            final_total = self._money(line_total - discount)
            total_discount += discount
            removed_quantity = int(chosen.get("removed_quantity", 0)) if chosen else 0
            effective_quantity = int(chosen.get("effective_quantity", line.quantity)) if chosen else line.quantity

            line_breakdown.append(
                {
                    "line_index": line.line_index,
                    "product_id": line.product_id,
                    "quantity": line.quantity,
                    "unit_price": float(self._money(line.unit_price)),
                    "line_total": float(line_total),
                    "discount": float(discount),
                    "final_total": float(final_total),
                    "effective_quantity": effective_quantity,
                    "removed_quantity": removed_quantity,
                    "applied_promotion_id": applied_id,
                }
            )

            if chosen and discount > 0:
                promotion_id = int(chosen["promotion_id"])
                entry = applied_promotions.get(promotion_id)
                if not entry:
                    entry = {
                        "promotion_id": promotion_id,
                        "name": chosen["name"],
                        "type": chosen["type"],
                        "priority": chosen["priority"],
                        "discount_amount": Decimal("0"),
                        "line_indices": [],
                    }
                    applied_promotions[promotion_id] = entry
                entry["discount_amount"] += discount
                entry["line_indices"].append(line.line_index)

        subtotal = self._money(subtotal)
        total_discount = self._money(total_discount)
        total_after_discount = self._money(subtotal - total_discount)

        applied_list = []
        for value in applied_promotions.values():
            applied_list.append(
                {
                    "promotion_id": value["promotion_id"],
                    "name": value["name"],
                    "type": value["type"],
                    "priority": value["priority"],
                    "discount_amount": float(self._money(value["discount_amount"])),
                    "line_indices": sorted(value["line_indices"]),
                }
            )
        applied_list.sort(key=lambda item: (item["priority"], item["promotion_id"]))

        return {
            "order_subtotal": float(subtotal),
            "total_discount": float(total_discount),
            "total_after_discount": float(total_after_discount),
            "applied_promotions": applied_list,
            "line_discounts": line_breakdown,
        }

    def _evaluate_rule(self, rule: PromotionRule, lines: list[PromotionLine]) -> dict[int, dict[str, Any]]:
        if rule.type == PromotionType.spend_and_save:
            return self._apply_spend_and_save(rule, lines)
        if rule.type == PromotionType.buy_and_get_free:
            return self._apply_buy_and_get_free(rule, lines)
        if rule.type == PromotionType.tiered_pricing:
            return self._apply_tiered_pricing(rule, lines)
        if rule.type == PromotionType.purchase_limit:
            return self._apply_purchase_limit(rule, lines)
        return {}

    def _apply_spend_and_save(
        self,
        rule: PromotionRule,
        lines: list[PromotionLine],
    ) -> dict[int, dict[str, Any]]:
        threshold = Decimal(str(rule.conditions.get("spend_threshold", "0")))
        save_amount = Decimal(str(rule.conditions.get("save_amount", rule.discount_value)))
        subtotal = sum((line.line_total for line in lines), Decimal("0"))
        if threshold <= 0 or save_amount <= 0 or subtotal < threshold:
            return {}

        per_line: dict[int, dict[str, Any]] = {}
        allocated = Decimal("0")

        for index, line in enumerate(lines):
            if index == len(lines) - 1:
                discount = self._money(save_amount - allocated)
            else:
                ratio = line.line_total / subtotal if subtotal > 0 else Decimal("0")
                discount = self._money(save_amount * ratio)
                allocated += discount

            per_line[line.line_index] = {
                "promotion_id": rule.id,
                "name": rule.name,
                "type": rule.type.value,
                "priority": rule.priority,
                "discount": min(discount, self._money(line.line_total)),
            }

        return per_line

    def _apply_buy_and_get_free(
        self,
        rule: PromotionRule,
        lines: list[PromotionLine],
    ) -> dict[int, dict[str, Any]]:
        product_id = int(rule.conditions.get("product_id", 0))
        buy_qty = int(rule.conditions.get("buy_qty", 0))
        free_qty = int(rule.conditions.get("free_qty", 0))
        if product_id <= 0 or buy_qty <= 0 or free_qty <= 0:
            return {}

        per_line: dict[int, dict[str, Any]] = {}
        for line in lines:
            if line.product_id != product_id:
                continue
            eligible_free = (line.quantity // buy_qty) * free_qty
            if eligible_free <= 0:
                continue

            discount = self._money(line.unit_price * Decimal(eligible_free))
            per_line[line.line_index] = {
                "promotion_id": rule.id,
                "name": rule.name,
                "type": rule.type.value,
                "priority": rule.priority,
                "discount": min(discount, self._money(line.line_total)),
            }

        return per_line

    def _apply_tiered_pricing(
        self,
        rule: PromotionRule,
        lines: list[PromotionLine],
    ) -> dict[int, dict[str, Any]]:
        product_id = int(rule.conditions.get("product_id", 0))
        tiers = rule.conditions.get("tiers", [])
        if product_id <= 0 or not isinstance(tiers, list):
            return {}

        parsed_tiers: list[tuple[int, Decimal]] = []
        for tier in tiers:
            if not isinstance(tier, dict):
                continue
            min_qty = int(tier.get("min_qty", 0))
            unit_price = Decimal(str(tier.get("unit_price", "0")))
            if min_qty > 0 and unit_price > 0:
                parsed_tiers.append((min_qty, unit_price))
        parsed_tiers.sort(key=lambda item: item[0])

        per_line: dict[int, dict[str, Any]] = {}
        for line in lines:
            if line.product_id != product_id:
                continue

            chosen_price = None
            for min_qty, tier_price in parsed_tiers:
                if line.quantity >= min_qty:
                    chosen_price = tier_price
            if chosen_price is None or chosen_price >= line.unit_price:
                continue

            discount = self._money((line.unit_price - chosen_price) * Decimal(line.quantity))
            per_line[line.line_index] = {
                "promotion_id": rule.id,
                "name": rule.name,
                "type": rule.type.value,
                "priority": rule.priority,
                "discount": min(discount, self._money(line.line_total)),
            }

        return per_line

    def _apply_purchase_limit(
        self,
        rule: PromotionRule,
        lines: list[PromotionLine],
    ) -> dict[int, dict[str, Any]]:
        # Note: purchase limit is enforced per-order only, not across historical orders for the same customer.
        product_id = int(rule.conditions.get("product_id", 0))
        max_qty = int(rule.conditions.get("max_qty", 0))
        if product_id <= 0 or max_qty <= 0:
            return {}

        per_line: dict[int, dict[str, Any]] = {}
        for line in lines:
            if line.product_id != product_id or line.quantity <= max_qty:
                continue

            removed_quantity = line.quantity - max_qty
            discount = self._money(line.unit_price * Decimal(removed_quantity))

            per_line[line.line_index] = {
                "promotion_id": rule.id,
                "name": rule.name,
                "type": rule.type.value,
                "priority": rule.priority,
                "discount": min(discount, self._money(line.line_total)),
                "removed_quantity": removed_quantity,
                "effective_quantity": max_qty,
            }

        return per_line

    def _active_rules(self, rules: list[PromotionRule]) -> list[PromotionRule]:
        now = datetime.now(timezone.utc)
        active: list[PromotionRule] = []
        for rule in rules:
            if not rule.is_active:
                continue
            if rule.start_date and rule.start_date > now:
                continue
            if rule.end_date and rule.end_date < now:
                continue
            active.append(rule)
        active.sort(key=lambda item: (item.priority, item.id))
        return active

    def _normalize_lines(self, order_lines: list[dict[str, Any]]) -> list[PromotionLine]:
        lines: list[PromotionLine] = []
        for index, line in enumerate(order_lines):
            qty = int(line.get("quantity", 0))
            unit_price = Decimal(str(line.get("unit_price", 0)))
            product_id = int(line.get("product_id", 0))
            if qty <= 0 or unit_price <= 0 or product_id <= 0:
                continue
            lines.append(
                PromotionLine(
                    line_index=index,
                    product_id=product_id,
                    quantity=qty,
                    unit_price=self._money(unit_price),
                )
            )
        return lines

    def _money(self, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def _is_better_candidate(
        self,
        candidate: dict[str, Any],
        current: dict[str, Any] | None,
    ) -> bool:
        if current is None:
            return True

        candidate_discount = self._money(candidate["discount"])
        current_discount = self._money(current["discount"])

        if candidate_discount > current_discount:
            return True
        if candidate_discount < current_discount:
            return False

        if candidate["priority"] < current["priority"]:
            return True
        if candidate["priority"] > current["priority"]:
            return False

        return candidate["promotion_id"] < current["promotion_id"]

    def _require_session(self) -> AsyncSession:
        if not self.session:
            raise RuntimeError("PromotionService requires a database session for this operation")
        return self.session

    def _require_repository(self) -> PromotionRepository:
        if not self.repository:
            raise RuntimeError("PromotionService requires a database session for this operation")
        return self.repository
