from pydantic import BaseModel


class DailyAnalyticsResponse(BaseModel):
    date: str
    transaction_volume: int
    total_revenue: float
    conversion_rate: float
    active_users: int
    dispute_rate: float
