"""
KPI endpoints.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.kpi import KPIResponse, KPIDashboard, VehicleKPI
from app.services.kpi import KPIService
from app.api.v1.auth import get_current_user

router = APIRouter(prefix="/kpis", tags=["KPIs"])


@router.get("", response_model=KPIResponse)
async def get_kpis(
    start: datetime = Query(..., description="Start date (ISO format)"),
    end: datetime = Query(..., description="End date (ISO format)"),
    route_plan_id: Optional[UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get KPIs for a date range.

    Metrics returned:
    - Distance: total_km_planned, total_km_executed, km_variance_percent
    - Time: avg_delivery_time_min, avg_travel_time_min
    - Deliveries: total, on_time, late, failed rates
    - Capacity: weight, volume, utilization
    - Cost: estimated, actual, variance
    - Fleet: vehicles_used, avg_stops_per_vehicle
    """
    kpi_service = KPIService(db)
    return kpi_service.calculate_kpis(start, end, route_plan_id)


@router.get("/dashboard", response_model=KPIDashboard)
async def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get real-time dashboard statistics.

    Returns:
    - Order counts by status
    - Today's performance summary
    - Vehicle availability
    - Active route plan info
    """
    kpi_service = KPIService(db)
    return kpi_service.get_dashboard_stats()


@router.get("/vehicles/{vehicle_id}", response_model=VehicleKPI)
async def get_vehicle_kpis(
    vehicle_id: UUID,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get KPIs for a specific vehicle."""
    kpi_service = KPIService(db)
    return kpi_service.get_vehicle_kpis(vehicle_id, start, end)
