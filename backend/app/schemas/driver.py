"""
Pydantic schemas for Driver API.
"""
from datetime import datetime
from typing import Optional, List
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.order import FailureReason


class GPSPingRequest(BaseModel):
    """GPS ping request from driver app."""
    vehicle_id: UUID
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    speed: Optional[float] = Field(None, ge=0, description="Speed in km/h")
    heading: Optional[float] = Field(None, ge=0, le=360, description="Heading in degrees")


class GPSPingResponse(BaseModel):
    """GPS ping response."""
    id: UUID
    vehicle_id: UUID
    ts: datetime
    lat: float
    lon: float
    speed: Optional[float]


class DriverEventRequest(BaseModel):
    """Driver event request."""
    vehicle_id: UUID
    order_id: Optional[UUID] = None
    event_type: str = Field(..., description="ROUTE_STARTED, ARRIVED, DELIVERED, FAILED, NOTE")
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    notes: Optional[str] = None


class DriverEventResponse(BaseModel):
    """Driver event response."""
    id: UUID
    route_plan_id: UUID
    vehicle_id: UUID
    order_id: Optional[UUID]
    event_type: str
    ts: datetime
    lat: Optional[float]
    lon: Optional[float]
    notes: Optional[str]


class DriverStopResponse(BaseModel):
    """Driver stop response."""
    id: UUID
    sequence: int
    order_id: UUID
    order_customer_name: str
    order_address: str
    order_phone: Optional[str]
    order_lat: float
    order_lon: float
    time_window_start: datetime
    time_window_end: datetime
    planned_arrival: datetime
    planned_departure: datetime
    status: str
    frozen: bool
    distance_from_prev_km: float


class DriverRouteResponse(BaseModel):
    """Driver route response."""
    route_plan_id: UUID
    vehicle_id: UUID
    vehicle_plate: str
    vehicle_name: str
    status: str
    stops: List[DriverStopResponse]
    total_stops: int
    completed_stops: int
    remaining_stops: int
    total_distance_km: float
    current_lat: Optional[float]
    current_lon: Optional[float]

    class Config:
        from_attributes = True


class CompleteStopRequest(BaseModel):
    """Complete stop request."""
    vehicle_id: UUID
    order_id: UUID
    success: bool
    notes: Optional[str] = None
    failure_reason: Optional[str] = Field(
        None, 
        description="ABSENT, WRONG_ADDRESS, REFUSED, DAMAGED, OTHER"
    )
