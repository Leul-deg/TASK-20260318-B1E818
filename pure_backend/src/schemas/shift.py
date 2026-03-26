from datetime import date, datetime, time

from pydantic import BaseModel

from src.models.shift import ShiftStatus


class ShiftCreate(BaseModel):
    user_id: int
    shift_date: date
    start_time: time
    end_time: time


class ShiftResponse(BaseModel):
    id: int
    user_id: int
    shift_date: date
    start_time: time
    end_time: time
    status: ShiftStatus
    created_at: datetime
    updated_at: datetime
