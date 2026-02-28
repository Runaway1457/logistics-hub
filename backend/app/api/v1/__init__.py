"""
API v1 router combining all endpoints.
"""
from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.orders import router as orders_router
from app.api.v1.vehicles import router as vehicles_router
from app.api.v1.routes import router as routes_router
from app.api.v1.kpis import router as kpis_router
from app.api.v1.driver import router as driver_router
from app.api.v1.ingest import router as ingest_router

api_router = APIRouter(prefix="/api/v1")

# Include all routers
api_router.include_router(auth_router)
api_router.include_router(orders_router)
api_router.include_router(vehicles_router)
api_router.include_router(routes_router)
api_router.include_router(kpis_router)
api_router.include_router(driver_router)
api_router.include_router(ingest_router)
