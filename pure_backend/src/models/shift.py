from datetime import date, datetime, time
from enum import Enum

from sqlalchemy import Date, DateTime, Enum as SqlEnum, ForeignKey, Integer, Time, func
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base


class ShiftStatus(str, Enum):
    scheduled = "scheduled"
    checked_in = "checked_in"
    checked_out = "checked_out"
    cancelled = "cancelled"


class Shift(Base):
    __tablename__ = "shifts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    shift_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    status: Mapped[ShiftStatus] = mapped_column(
        SqlEnum(ShiftStatus, name="shift_status", native_enum=False),
        nullable=False,
        default=ShiftStatus.scheduled,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
