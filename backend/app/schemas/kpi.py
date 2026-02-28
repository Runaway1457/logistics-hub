"""
KPI schemas.
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.common import BaseSchema


class KPIResponse(BaseSchema):
    """Schema for KPI response."""

    period_start: datetime
    period_end: datetime

    # Distance metrics
    total_km_planned: float
    total_km_executed: float
    km_variance_percent: float

    # Time metrics
    avg_delivery_time_min: float
    avg_travel_time_min: float

    # Delivery metrics
    total_deliveries: int
    deliveries_on_time: int
    deliveries_late: int
    deliveries_failed: int
    on_time_rate: float
    failure_rate: float

    # Capacity metrics
    total_weight_delivered: float
    total_volume_delivered: float
    avg_capacity_utilization: float

    # Cost metrics
    estimated_cost: float
    actual_cost: float
    cost_variance_percent: float

    # Fleet metrics
    vehicles_used: int
    avg_stops_per_vehicle: float


class KPIComparison(BaseSchema):
    """Schema for KPI comparison (planned vs executed)."""

    metric: str
    planned: float
    executed: float
    variance: float
    variance_percent: float


class KPIDashboard(BaseSchema):
    """Schema for dashboard KPI summary."""

    # Real-time counts
    pending_orders: int
    in_progress_orders: int
    completed_orders: int
    failed_orders: int

    # Today's performance
    today_deliveries: int
    today_on_time_rate: float
    today_km_executed: float
    today_estimated_cost: float

    # Fleet status
    vehicles_available: int
    vehicles_on_route: int
    vehicles_maintenance: int

    # Active route plan
    active_route_plan_id: Optional[str] = None
    active_route_plan_status: Optional[str] = None


class VehicleKPI(BaseSchema):
    """Schema for vehicle-specific KPIs."""

    vehicle_id: str
    vehicle_name: str
    vehicle_plate: str
    vehicle_type: str

    total_deliveries: int
    total_km: float
    total_time_sec: int
    on_time_rate: float
    failure_rate: float
    estimated_cost: float
    capacity_utilization: float
