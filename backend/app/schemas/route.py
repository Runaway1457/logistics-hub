"""
Route and optimization schemas.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.route import RoutePlanStatus, RouteStopStatus
from app.schemas.common import BaseSchema


# Route Stop Schemas
class RouteStopBase(BaseModel):
    """Base route stop schema."""

    vehicle_id: UUID
    order_id: UUID
    sequence: int
    planned_arrival: datetime
    planned_departure: datetime
    planned_distance_from_prev_km: float
    planned_travel_time_sec: int


class RouteStopResponse(RouteStopBase, BaseSchema):
    """Schema for route stop response."""

    id: UUID
    route_plan_id: UUID
    actual_arrival: Optional[datetime] = None
    actual_departure: Optional[datetime] = None
    status: RouteStopStatus
    frozen: bool
    notes: Optional[str] = None

    # Related data (populated on request)
    order: Optional[dict] = None
    vehicle: Optional[dict] = None


class RouteStopWithDetails(RouteStopResponse):
    """Route stop with order and vehicle details."""

    order_customer_name: Optional[str] = None
    order_address: Optional[str] = None
    order_lat: Optional[float] = None
    order_lon: Optional[float] = None
    vehicle_plate: Optional[str] = None
    vehicle_name: Optional[str] = None


# Route Plan Schemas
class RoutePlanBase(BaseModel):
    """Base route plan schema."""

    algo_used: str = "heuristic"
    hub_lat: float
    hub_lon: float


class RoutePlanCreate(BaseModel):
    """Schema for creating a route plan."""

    algo_used: str = "heuristic"


class RoutePlanResponse(RoutePlanBase, BaseSchema):
    """Schema for route plan response."""

    id: UUID
    status: RoutePlanStatus
    total_distance_km: float
    total_time_sec: int
    notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class RoutePlanWithStops(RoutePlanResponse):
    """Route plan with all stops."""

    stops: list[RouteStopWithDetails] = []


# Optimization Schemas
class OptimizeRequest(BaseModel):
    """Schema for optimization request."""

    order_ids: Optional[list[UUID]] = None  # If None, optimize all pending
    vehicle_ids: Optional[list[UUID]] = None  # If None, use all available
    algo: str = Field(default="heuristic", pattern="^(heuristic|ortools)$")
    reoptimize: bool = False  # Reoptimize existing plan


class OptimizeResponse(BaseModel):
    """Schema for optimization response."""

    route_plan_id: UUID
    status: RoutePlanStatus
    algo_used: str
    total_stops: int
    total_vehicles_used: int
    total_distance_km: float
    total_time_sec: int
    unassigned_orders: list[UUID] = []


# Execution Event Schemas
class ExecutionEventCreate(BaseModel):
    """Schema for creating an execution event."""

    vehicle_id: UUID
    order_id: Optional[UUID] = None
    event_type: str = Field(..., pattern="^(ROUTE_STARTED|ARRIVED|DELIVERED|FAILED|NOTE)$")
    lat: Optional[float] = None
    lon: Optional[float] = None
    notes: Optional[str] = None


class ExecutionEventResponse(ExecutionEventCreate, BaseSchema):
    """Schema for execution event response."""

    id: UUID
    route_plan_id: UUID
    ts: datetime
    created_at: datetime


# Route Grouping for Dashboard
class VehicleRoute(BaseModel):
    """Schema for a single vehicle's route."""

    vehicle_id: UUID
    vehicle_name: str
    vehicle_plate: str
    vehicle_type: str
    stops: list[RouteStopWithDetails]
    total_distance_km: float
    total_time_sec: int
    estimated_cost: float


class RoutesByVehicle(BaseModel):
    """Schema for routes grouped by vehicle."""

    route_plan_id: UUID
    route_plan_status: RoutePlanStatus
    created_at: datetime
    vehicles: list[VehicleRoute]
    total_distance_km: float
    total_time_sec: float
