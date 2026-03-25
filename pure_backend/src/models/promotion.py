from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import Boolean, DateTime, Enum as SqlEnum, Integer, JSON, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class PromotionType(str, Enum):
    spend_and_save = "spend_and_save"
    buy_and_get_free = "buy_and_get_free"
    tiered_pricing = "tiered_pricing"
    purchase_limit = "purchase_limit"


class PromotionRule(Base):
    __tablename__ = "promotion_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[PromotionType] = mapped_column(
        SqlEnum(PromotionType, name="promotion_type", native_enum=False),
        nullable=False,
    )
    conditions: Mapped[dict] = mapped_column(JSON, nullable=False)
    discount_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
