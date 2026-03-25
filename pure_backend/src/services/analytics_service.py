from datetime import date, datetime, time, timedelta
from io import StringIO

from sqlalchemy.ext.asyncio import AsyncSession

from src.repositories.analytics_repository import AnalyticsRepository


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = AnalyticsRepository(session)

    async def daily_metrics(self, target_date: date) -> dict:
        start = datetime.combine(target_date, time.min)
        end = datetime.combine(target_date, time.max)

        order_stats = await self.repository.get_order_stats_for_date(start, end)
        settled_count = order_stats["settled_count"]
        total_orders = order_stats["total_orders"]
        total_revenue = order_stats["payment_revenue"]
        conversion_rate = float((settled_count / total_orders) * 100) if total_orders > 0 else 0.0

        active_users = await self.repository.get_active_users_for_date(start, end)
        disputes = await self.repository.get_dispute_count_for_date(start, end)
        dispute_rate = float((disputes / settled_count) * 100) if settled_count > 0 else 0.0

        return {
            "date": target_date.isoformat(),
            "transaction_volume": settled_count,
            "total_revenue": round(total_revenue, 2),
            "conversion_rate": round(conversion_rate, 2),
            "active_users": active_users,
            "dispute_rate": round(dispute_rate, 2),
        }

    async def export_csv(self, start_date: date, end_date: date) -> str:
        # NOTE: this currently builds the full CSV in memory before streaming.
        output = StringIO()
        output.write("date,transaction_volume,total_revenue,conversion_rate,active_users,dispute_rate\n")

        current = start_date
        while current <= end_date:
            row = await self.daily_metrics(current)
            output.write(
                f"{row['date']},{row['transaction_volume']},{row['total_revenue']},"
                f"{row['conversion_rate']},{row['active_users']},{row['dispute_rate']}\n"
            )
            current += timedelta(days=1)

        return output.getvalue()
