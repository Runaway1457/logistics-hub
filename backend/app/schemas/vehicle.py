"""
Vehicle schemas.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.vehicle import VehicleType, VehicleStatus
from app.schemas.common import BaseSchema


class VehicleBase(BaseModel):
    """Base vehicle schema."""

    plate: str = Field(..., min_length=7, max_length=20)
    name: str = Field(..., min_length=2, max_length=100)
    type: VehicleType = VehicleType.MOTO
    capacity_weight: float = Field(default=50.0, ge=1, le=5000)
    capacity_volume: float = Field(default=0.5, ge=0.1, le=50)
    cost_per_km: float = Field(default=0.50, ge=0.01, le=10)


class VehicleCreate(VehicleBase):
    """Schema for creating a vehicle."""

    driver_id: Optional[UUID] = None
    status: VehicleStatus = VehicleStatus.AVAILABLE


class VehicleUpdate(BaseModel):
    """Schema for updating a vehicle."""

    plate: Optional[str] = Field(None, min_length=7, max_length=20)
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    type: Optional[VehicleType] = None
    capacity_weight: Optional[float] = Field(None, ge=1, le=5000)
    capacity_volume: Optional[float] = Field(None, ge=0.1, le=50)
    cost_per_km: Optional[float] = Field(None, ge=0.01, le=10)
    status: Optional[VehicleStatus] = None
    driver_id: Optional[UUID] = None
    current_lat: Optional[float] = None
    current_lon: Optional[float] = None


class VehicleResponse(VehicleBase, BaseSchema):
    """Schema for vehicle response."""

    id: UUID
    status: VehicleStatus
    driver_id: Optional[UUID] = None
    current_lat: Optional[float] = None
    current_lon: Optional[float] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class VehicleListResponse(BaseSchema):
    """Schema for paginated vehicle list."""

    total: int
    items: list[VehicleResponse]


class GPSPingCreate(BaseModel):
    """Schema for creating a GPS ping."""

    vehicle_id: UUID
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    speed: Optional[float] = Field(None, ge=0, le=200)
    heading: Optional[float] = Field(None, ge=0, le=360)


class GPSPingResponse(GPSPingCreate, BaseSchema):
    """Schema for GPS ping response."""

    id: UUID
    ts: datetime
    created_at: datetime
