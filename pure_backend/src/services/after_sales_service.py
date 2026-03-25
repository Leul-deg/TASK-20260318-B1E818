from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.after_sales import AfterSalesLine, AfterSalesOrder, AfterSalesStatus
from src.models.notification import NotificationEventType
from src.models.order import Order, OrderLine, OrderStatus
from src.models.payment import PaymentMethod, PaymentRecord
from src.models.user import User, UserRole
from src.repositories.after_sales_repository import AfterSalesRepository
from src.repositories.product_repository import ProductRepository
from src.repositories.user_repository import UserRepository
from src.services.audit_service import AuditService
from src.services.notification_service import NotificationService
from src.schemas.after_sales import AfterSalesCreateRequest


class AfterSalesService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = AfterSalesRepository(session)
        self.product_repository = ProductRepository(session)
        self.user_repository = UserRepository(session)
        self.audit_service = AuditService(session)
        self.notification_service = NotificationService(session)

    async def create_request(
        self,
        payload: AfterSalesCreateRequest,
        idempotency_key: str,
        current_user: User,
    ) -> AfterSalesOrder:
        existing = await self.repository.get_by_idempotency_key(idempotency_key)
        if existing:
            existing_order = await self._get_order(existing.original_order_id)
            if current_user.role not in {UserRole.admin, UserRole.store_manager} and existing_order.user_id != current_user.id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
            return existing

        original_order = await self._get_order(payload.original_order_id)
        self._ensure_order_access(original_order, current_user)

        if original_order.status != OrderStatus.settled:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only settled orders support after-sales")
        if not original_order.settled_at:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order settlement timestamp missing")

        settled_at = original_order.settled_at
        if settled_at.tzinfo is None:
            settled_at = settled_at.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) > settled_at + timedelta(days=7):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Return/exchange window exceeded (7 days)")

        order_line_map = {line.id: line for line in original_order.lines}
        if not payload.lines:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one line is required")

        requested_line_ids = [line.original_order_line_id for line in payload.lines]
        if len(requested_line_ids) != len(set(requested_line_ids)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Duplicate original_order_line_id entries are not allowed",
            )

        existing_after_sales = await self.repository.list_for_original_order(payload.original_order_id)
        non_rejected_existing = [
            order for order in existing_after_sales if order.status != AfterSalesStatus.rejected
        ]

        already_refunded_total = sum((Decimal(order.refund_amount) for order in non_rejected_existing), Decimal("0"))
        returned_quantity_by_line: dict[int, int] = {}
        for order in non_rejected_existing:
            for line in order.lines:
                returned_quantity_by_line[line.original_order_line_id] = (
                    returned_quantity_by_line.get(line.original_order_line_id, 0) + line.quantity
                )

        refund_amount = Decimal("0")
        after_sales_order = AfterSalesOrder(
            original_order_id=payload.original_order_id,
            type=payload.type,
            status=AfterSalesStatus.pending,
            reason=payload.reason,
            refund_amount=Decimal("0"),
            idempotency_key=idempotency_key,
        )
        await self.repository.create_order(after_sales_order)

        for line_input in payload.lines:
            original_line = order_line_map.get(line_input.original_order_line_id)
            if not original_line:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid original order line")

            already_returned_qty = returned_quantity_by_line.get(original_line.id, 0)
            remaining_qty = original_line.quantity - already_returned_qty
            if line_input.quantity > remaining_qty:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Return quantity exceeds available quantity after prior returns",
                )

            original_line_total = self._money(Decimal(original_line.line_total))
            quantity_decimal = Decimal(original_line.quantity)
            unit_refund_price = self._money(original_line_total / quantity_decimal)
            line_refund = self._money(unit_refund_price * Decimal(line_input.quantity))
            refund_amount += line_refund

            after_line = AfterSalesLine(
                after_sales_order_id=after_sales_order.id,
                original_order_line_id=original_line.id,
                product_id=original_line.product_id,
                quantity=line_input.quantity,
                unit_refund_price=unit_refund_price,
            )
            await self.repository.create_line(after_line)

        refund_amount = self._money(refund_amount)
        if refund_amount > self._money(original_order.grand_total):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refund amount cannot exceed original order total")

        if self._money(already_refunded_total + refund_amount) > self._money(original_order.grand_total):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Total refunds would exceed original order amount",
            )

        after_sales_order.refund_amount = refund_amount

        await self.audit_service.log_action(
            user_id=current_user.id,
            action="after_sales_created",
            resource_type="after_sales",
            resource_id=after_sales_order.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"original_order_status": original_order.status.value},
            after_snapshot={
                "status": after_sales_order.status.value,
                "type": after_sales_order.type.value,
                "refund_amount": float(refund_amount),
            },
        )
        await self.session.commit()
        return await self.get_by_id(after_sales_order.id, current_user)

    async def list_requests(self, offset: int, limit: int, current_user: User) -> tuple[list[AfterSalesOrder], int]:
        user_scope = None if current_user.role in {UserRole.admin, UserRole.store_manager} else current_user.id
        return await self.repository.list_orders(offset=offset, limit=limit, user_id=user_scope)

    async def get_by_id(self, after_sales_id: int, current_user: User) -> AfterSalesOrder:
        user_scope = None if current_user.role in {UserRole.admin, UserRole.store_manager} else current_user.id
        record = await self.repository.get_by_id(after_sales_id, user_id=user_scope)
        if not record:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="After-sales request not found")
        return record

    async def approve(self, after_sales_id: int, current_user: User) -> AfterSalesOrder:
        self._require_manager_role(current_user)
        record = await self.repository.get_by_id(after_sales_id)
        if not record:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="After-sales request not found")
        if record.status != AfterSalesStatus.pending:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only pending requests can be approved")

        record.status = AfterSalesStatus.approved
        await self.audit_service.log_action(
            user_id=current_user.id,
            action="after_sales_approved",
            resource_type="after_sales",
            resource_id=record.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"status": "pending"},
            after_snapshot={"status": "approved"},
        )
        await self.session.commit()
        return await self.get_by_id(after_sales_id, current_user)

    async def complete(self, after_sales_id: int, current_user: User) -> AfterSalesOrder:
        self._require_manager_role(current_user)
        record = await self.repository.get_by_id(after_sales_id)
        if not record:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="After-sales request not found")
        if record.status != AfterSalesStatus.approved:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only approved requests can be completed")

        original_order = await self._get_order(record.original_order_id)
        for line in record.lines:
            product = await self.product_repository.get_by_id(line.product_id)
            if product:
                product.stock = product.stock + line.quantity

        negative_payment = PaymentRecord(
            order_id=original_order.id,
            method=PaymentMethod.stored_value,
            amount=self._money(Decimal("0") - record.refund_amount),
            reference_number=f"AFTER-SALES-{record.id}",
        )
        self.session.add(negative_payment)

        record.status = AfterSalesStatus.completed
        record.completed_at = datetime.now(timezone.utc)

        if record.type.value == "return":
            original_lines = {line.id: line for line in original_order.lines}
            all_non_rejected = await self.repository.list_for_original_order(original_order.id)
            completed_returns = [
                order for order in all_non_rejected if order.status == AfterSalesStatus.completed and order.type.value == "return"
            ]
            returned_by_line: dict[int, int] = {}
            for order in completed_returns:
                for line in order.lines:
                    returned_by_line[line.original_order_line_id] = returned_by_line.get(line.original_order_line_id, 0) + line.quantity
            for line in record.lines:
                returned_by_line[line.original_order_line_id] = returned_by_line.get(line.original_order_line_id, 0) + line.quantity

            fully_returned = all(
                returned_by_line.get(line_id, 0) >= line.quantity for line_id, line in original_lines.items()
            )
            if fully_returned:
                original_order.status = OrderStatus.returned

        await self.audit_service.log_action(
            user_id=current_user.id,
            action="after_sales_completed",
            resource_type="after_sales",
            resource_id=record.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"status": "approved"},
            after_snapshot={"status": "completed", "reverse_settlement": float(record.refund_amount)},
        )
        await self.session.commit()

        original_order_total = self._money(Decimal(original_order.grand_total))
        refund_amount = self._money(Decimal(record.refund_amount))
        if original_order_total > Decimal("0") and refund_amount > self._money(original_order_total / Decimal("2")):
            recipients = await self.user_repository.list_by_role(UserRole.store_manager)
            if not recipients:
                recipients = await self.user_repository.list_by_role(UserRole.admin)

            for recipient in recipients:
                await self.notification_service.send_notification(
                    recipient_id=recipient.id,
                    event_type=NotificationEventType.budget_alert,
                    object_id=original_order.id,
                    title="High-Value Return Alert",
                    message=(
                        f"A return of {refund_amount} was processed for order {original_order.order_number}."
                    ),
                    related_object_type="order",
                )

        return await self.get_by_id(after_sales_id, current_user)

    async def reject(self, after_sales_id: int, reason: str | None, current_user: User) -> AfterSalesOrder:
        self._require_manager_role(current_user)
        record = await self.repository.get_by_id(after_sales_id)
        if not record:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="After-sales request not found")
        if record.status not in {AfterSalesStatus.pending, AfterSalesStatus.approved}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only pending or approved requests can be rejected",
            )

        before = record.status.value
        record.status = AfterSalesStatus.rejected
        record.rejection_reason = reason
        await self.audit_service.log_action(
            user_id=current_user.id,
            action="after_sales_rejected",
            resource_type="after_sales",
            resource_id=record.id,
            ip_address=getattr(current_user, "request_ip", None),
            before_snapshot={"status": before},
            after_snapshot={"status": "rejected", "reason": reason},
        )
        await self.session.commit()
        return await self.get_by_id(after_sales_id, current_user)

    async def _get_order(self, order_id: int) -> Order:
        stmt = select(Order).where(Order.id == order_id).options(selectinload(Order.lines))
        result = await self.session.execute(stmt)
        order = result.scalar_one_or_none()
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original order not found")
        return order

    def _require_manager_role(self, current_user: User) -> None:
        if current_user.role not in {UserRole.admin, UserRole.store_manager}:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role permissions")

    def _ensure_order_access(self, order: Order, current_user: User) -> None:
        if current_user.role in {UserRole.admin, UserRole.store_manager}:
            return
        if order.user_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="After-sales request not found")

    def _money(self, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
