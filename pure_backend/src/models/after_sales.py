from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import DateTime, Enum as SqlEnum, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base


class AfterSalesType(str, Enum):
    return_order = "return"
    exchange = "exchange"


class AfterSalesStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    completed = "completed"
    rejected = "rejected"


class AfterSalesOrder(Base):
    __tablename__ = "after_sales_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    original_order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    type: Mapped[AfterSalesType] = mapped_column(
        SqlEnum(
            AfterSalesType,
            name="after_sales_type",
            native_enum=False,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
        ),
        nullable=False,
    )
    status: Mapped[AfterSalesStatus] = mapped_column(
        SqlEnum(AfterSalesStatus, name="after_sales_status", native_enum=False),
        nullable=False,
        default=AfterSalesStatus.pending,
    )
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    refund_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lines: Mapped[list["AfterSalesLine"]] = relationship(
        back_populates="after_sales_order",
        cascade="all, delete-orphan",
    )


class AfterSalesLine(Base):
    __tablename__ = "after_sales_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    after_sales_order_id: Mapped[int] = mapped_column(
        ForeignKey("after_sales_orders.id", ondelete="CASCADE"), nullable=False
    )
    original_order_line_id: Mapped[int] = mapped_column(ForeignKey("order_lines.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_refund_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    after_sales_order: Mapped[AfterSalesOrder] = relationship(back_populates="lines")
