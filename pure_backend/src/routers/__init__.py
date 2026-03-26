from fastapi import APIRouter

from src.routers.after_sales import router as after_sales_router
from src.routers.audit_logs import router as audit_logs_router
from src.routers.analytics import router as analytics_router
from src.routers.auth import router as auth_router
from src.routers.cart import router as cart_router
from src.routers.health import router as health_router
from src.routers.notifications import router as notifications_router
from src.routers.operation_config import router as operation_config_router
from src.routers.orders import router as orders_router
from src.routers.features import router as features_router
from src.routers.projects import router as projects_router
from src.routers.promotions import router as promotions_router
from src.routers.products import router as products_router
from src.routers.shifts import router as shifts_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router)
api_router.include_router(products_router)
api_router.include_router(cart_router)
api_router.include_router(promotions_router)
api_router.include_router(orders_router)
api_router.include_router(after_sales_router)
api_router.include_router(projects_router)
api_router.include_router(notifications_router)
api_router.include_router(audit_logs_router)
api_router.include_router(features_router)
api_router.include_router(analytics_router)
api_router.include_router(operation_config_router)
api_router.include_router(shifts_router)
