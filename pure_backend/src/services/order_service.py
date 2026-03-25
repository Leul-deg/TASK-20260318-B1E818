from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.models.order import Order, OrderLine, OrderStatus
from src.models.payment import PaymentRecord
from src.models.user import User, UserRole
from src.repositories.cart_repository import CartRepository
from src.repositories.order_repository import OrderRepository
from src.repositories.payment_repository import PaymentRepository
from src.repositories.product_repository import ProductRepository
from src.services.audit_service import AuditService
from src.services.promotion_service import PromotionService


class OrderService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.order_repository = OrderRepository(session)
        self.cart_repository = CartRepository(session)
        self.product_repository = ProductRepository(session)
        self.payment_repository = PaymentRepository(session)
        self.audit_service = AuditService(session)
        self.promotion_service = PromotionService(session=session)

    async def create_order_from_cart(
        self,
        current_user: User,
        whole_order_discount: dict | None = None,
    ) -> Order:
        cart = await self.cart_repository.get_or_create_cart(current_user.id)
        cart_items = await self.cart_repository.list_items(cart.id)
        if not cart_items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")

        order_lines_input: list[dict] = []
        product_cache: dict[int, dict] = {}
        for item in cart_items:
            product = await self.product_repository.get_by_id(item.product_id)
            if not product:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
            if product.status.value != "active":
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product is inactive")
            if product.stock < item.quantity:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient stock")

            product_cache[item.product_id] = {
                "product": product,
                "quantity": item.quantity,
            }
            order_lines_input.append(
                {
                    "product_id": item.product_id,
                    "quantity": item.quantity,
                    "unit_price": str(product.price),
                }
            )

        promo_result = await self.promotion_service.evaluate_order_promotions(order_lines_input)
        line_discounts = {line["line_index"]: line for line in promo_result["line_discounts"]}

        subtotal = Decimal("0")
        discount_total = Decimal("0")
        created_lines: list[OrderLine] = []

        order = Order(
            order_number=self._generate_order_number(),
            user_id=current_user.id,
            status=OrderStatus.pending,
            subtotal=Decimal("0"),
            discount_total=Decimal("0"),
            grand_total=Decimal("0"),
        )
        await self.order_repository.create_order(order)

        for index, item in enumerate(cart_items):
            product = product_cache[item.product_id]["product"]
            line_meta = line_discounts.get(index, {})

            effective_quantity = int(line_meta.get("effective_quantity", item.quantity))
            removed_quantity = int(line_meta.get("removed_quantity", 0))
            if effective_quantity < 0:
                effective_quantity = 0

            line_subtotal = self._money(product.price * Decimal(item.quantity))
            line_discount = self._money(Decimal(str(line_meta.get("discount", 0))))
            line_total = self._money(line_subtotal - line_discount)

            subtotal += line_subtotal
            discount_total += line_discount

            if effective_quantity > 0:
                product.stock = product.stock - effective_quantity

            line = OrderLine(
                order_id=order.id,
                product_id=product.id,
                product_name=product.name,
                unit_price=product.price,
                quantity=effective_quantity,
                line_total=line_total,
                discount_amount=line_discount,
                promotion_id=line_meta.get("applied_promotion_id"),
            )
            await self.order_repository.create_order_line(line)
            created_lines.append(line)

            if removed_quantity > 0 and effective_quantity == 0:
                pass

        whole_discount_amount = self._calculate_whole_order_discount(subtotal - discount_total, whole_order_discount)

        if whole_discount_amount > Decimal("0") and created_lines:
            self._allocate_whole_discount_to_lines(created_lines, whole_discount_amount)

        discount_total = self._money(discount_total + whole_discount_amount)
        grand_total = self._money(subtotal - discount_total)

        order.subtotal = self._money(subtotal)
        order.discount_total = discount_total
        order.grand_total = grand_total

        await self.cart_repository.clear_cart(cart.id)
        await self.session.commit()
        await self.session.refresh(order)
        return await self.get_order(order.id, current_user)

    async def list_orders(
        self,
        current_user: User,
        offset: int,
        limit: int,
        status_filter: OrderStatus | None,
        start_date: datetime | None,
        end_date: datetime | None,
    ) -> tuple[list[Order], int]:
        user_scope = None if self._can_manage_all_orders(current_user) else current_user.id
        return await self.order_repository.list_orders(
            offset=offset,
            limit=limit,
            status=status_filter,
            start_date=start_date,
            end_date=end_date,
            user_id=user_scope,
        )

    async def get_order(self, order_id: int, current_user: User) -> Order:
        user_scope = None if self._can_manage_all_orders(current_user) else current_user.id
        order = await self.order_repository.get_by_id(order_id, user_id=user_scope)
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
        return order

    async def void_order(self, order_id: int, current_user: User) -> Order:
        order = await self.get_order(order_id, current_user)
        if order.status != OrderStatus.pending:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only pending orders can be voided")

        for line in order.lines:
            product = await self.product_repository.get_by_id(line.product_id)
            if product:
                product.stock = product.stock + line.quantity

        order.status = OrderStatus.voided
        order.voided_at = datetime.now(timezone.utc)
        await self.session.commit()
        await self.session.refresh(order)
        return await self.get_order(order_id, current_user)

    async def auto_void_expired_orders(self) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=30)
        expired_orders = await self.order_repository.get_pending_expired(cutoff)
        count = 0
        for order in expired_orders:
            for line in order.lines:
                product = await self.product_repository.get_by_id(line.product_id)
                if product:
                    product.stock = product.stock + line.quantity
            order.status = OrderStatus.voided
            order.voided_at = datetime.now(timezone.utc)
            count += 1

        if count > 0:
            await self.session.commit()
        return count

    async def get_receipt(self, order_id: int, current_user: User) -> dict:
        order = await self.get_order(order_id, current_user)
        payments = await self.payment_repository.list_by_order_id(order.id)
        return {
            "order_number": order.order_number,
            "timestamp": order.created_at,
            "store": {
                "name": settings.store_name,
                "address": settings.store_address,
                "phone": settings.store_phone,
            },
            "lines": [
                {
                    "id": line.id,
                    "product_id": line.product_id,
                    "product_name": line.product_name,
                    "unit_price": line.unit_price,
                    "quantity": line.quantity,
                    "line_total": line.line_total,
                    "discount_amount": line.discount_amount,
                    "promotion_id": line.promotion_id,
                }
                for line in order.lines
            ],
            "subtotal": order.subtotal,
            "discount_total": order.discount_total,
            "grand_total": order.grand_total,
            "payment": {
                "method": ", ".join([payment.method.value for payment in payments]) if payments else "pending",
                "status": order.status.value,
            },
        }

    async def add_payment(
        self,
        order_id: int,
        current_user: User,
        method,
        amount: Decimal,
        reference_number: str | None,
    ) -> tuple[PaymentRecord, Decimal, Decimal, str]:
        order = await self.get_order(order_id, current_user)

        if order.status == OrderStatus.voided:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot pay a voided order")
        if order.status == OrderStatus.settled:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order already settled")
        if order.status == OrderStatus.returned:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot add payment to a returned order")

        current_paid_total = self._money(Decimal(str(await self.payment_repository.sum_paid_for_order(order.id))))
        grand_total = self._money(order.grand_total)
        remaining_before_payment = self._money(max(Decimal("0"), grand_total - current_paid_total))
        payment_amount = self._money(amount)
        if payment_amount > remaining_before_payment:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment amount exceeds remaining balance. Remaining: {remaining_before_payment}",
            )

        payment = PaymentRecord(
            order_id=order.id,
            method=method,
            amount=payment_amount,
            reference_number=reference_number,
        )
        await self.payment_repository.create_payment(payment)

        paid_total = self._money(Decimal(str(await self.payment_repository.sum_paid_for_order(order.id))))

        if paid_total >= grand_total:
            before_status = order.status.value
            order.status = OrderStatus.settled
            order.settled_at = datetime.now(timezone.utc)
            await self.audit_service.log_action(
                user_id=current_user.id,
                action="order_settled",
                resource_type="order",
                resource_id=order.id,
                ip_address=getattr(current_user, "request_ip", None),
                before_snapshot={"status": before_status},
                after_snapshot={"status": order.status.value, "settled_at": str(order.settled_at)},
            )

        await self.session.commit()
        await self.session.refresh(payment)

        remaining_due = self._money(max(Decimal("0"), grand_total - paid_total))
        return payment, paid_total, remaining_due, order.status.value

    async def list_payments(self, order_id: int, current_user: User) -> tuple[list[PaymentRecord], Decimal, Decimal, str]:
        order = await self.get_order(order_id, current_user)
        payments = await self.payment_repository.list_by_order_id(order.id)
        paid_total = self._money(Decimal(str(await self.payment_repository.sum_paid_for_order(order.id))))
        grand_total = self._money(order.grand_total)
        remaining_due = self._money(max(Decimal("0"), grand_total - paid_total))
        return payments, paid_total, remaining_due, order.status.value

    def _generate_order_number(self) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
        return f"ORD-{ts}-{uuid4().hex[:8]}"

    def _calculate_whole_order_discount(
        self,
        amount_after_item_discounts: Decimal,
        whole_order_discount: dict | None,
    ) -> Decimal:
        if not whole_order_discount:
            return Decimal("0")

        discount_type = whole_order_discount.get("type")
        discount_value = Decimal(str(whole_order_discount.get("value", 0)))
        if discount_value <= 0:
            return Decimal("0")

        if discount_type == "percentage":
            discount = self._money(amount_after_item_discounts * discount_value / Decimal("100"))
        elif discount_type == "fixed":
            discount = self._money(discount_value)
        else:
            return Decimal("0")

        return min(discount, self._money(amount_after_item_discounts))

    def _money(self, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def _allocate_whole_discount_to_lines(self, lines: list[OrderLine], whole_discount_amount: Decimal) -> None:
        subtotal = sum((self._money(line.unit_price * Decimal(line.quantity)) for line in lines), Decimal("0"))
        if subtotal <= 0:
            return

        allocated = Decimal("0")
        for index, line in enumerate(lines):
            if index == len(lines) - 1:
                share = self._money(whole_discount_amount - allocated)
            else:
                ratio = self._money(line.unit_price * Decimal(line.quantity)) / subtotal
                share = self._money(whole_discount_amount * ratio)
                allocated += share

            max_line_total = self._money(line.unit_price * Decimal(line.quantity))
            line.discount_amount = self._money(line.discount_amount + min(share, max_line_total))
            line.line_total = self._money(max_line_total - line.discount_amount)

    def _can_manage_all_orders(self, current_user: User) -> bool:
        return current_user.role in {UserRole.admin, UserRole.store_manager}
