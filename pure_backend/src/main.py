import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.database import AsyncSessionLocal
from src.events.dispatcher import event_dispatcher
from src.events.handlers import (
    handle_high_value_return,
    handle_project_deactivated,
    handle_project_reviewed,
    handle_project_submitted,
)
from src.middleware.error_handler import ErrorHandlingMiddleware, add_exception_handlers
from src.middleware.request_logging import RequestLoggingMiddleware
from src.routers import api_router
from src.services.order_service import OrderService
from src.utils.logging import configure_logging

configure_logging()

logger = logging.getLogger(__name__)


async def _auto_void_orders_loop(stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            async with AsyncSessionLocal() as session:
                service = OrderService(session)
                await service.auto_void_expired_orders()
        except Exception as e:
            logger.error("Auto-void loop error", exc_info=e)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=60)
        except TimeoutError:
            continue


@asynccontextmanager
async def lifespan(_: FastAPI):
    event_dispatcher.subscribe("project_submitted", handle_project_submitted)
    event_dispatcher.subscribe("project_reviewed", handle_project_reviewed)
    event_dispatcher.subscribe("high_value_return", handle_high_value_return)
    event_dispatcher.subscribe("project_deactivated", handle_project_deactivated)

    stop_event = asyncio.Event()
    task = asyncio.create_task(_auto_void_orders_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        await task


app = FastAPI(title="Pure Backend", version="0.1.0", lifespan=lifespan)

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(ErrorHandlingMiddleware)
add_exception_handlers(app)

app.include_router(api_router)
