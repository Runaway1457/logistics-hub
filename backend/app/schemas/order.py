"""
Order schemas.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.order import OrderStatus, FailureReason, SourceChannel
from app.schemas.common import BaseSchema


class OrderBase(BaseModel):
    """Base order schema."""

    customer_name: str = Field(..., min_length=2, max_length=255)
    customer_phone: Optional[str] = Field(None, max_length=50)
    address_text: str = Field(..., min_length=5)
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    weight: float = Field(default=1.0, ge=0.01, le=1000)
    volume: float = Field(default=0.01, ge=0.001, le=100)
    priority: int = Field(default=5, ge=1, le=10)
    time_window_start: datetime
    time_window_end: datetime
    notes: Optional[str] = None

    @field_validator('time_window_end')
    @classmethod
    def validate_time_window(cls, v, info):
        """Validate that time_window_end is after time_window_start."""
        start = info.data.get('time_window_start')
        if start and v <= start:
            raise ValueError('time_window_end must be after time_window_start')
        return v


class OrderCreate(OrderBase):
    """Schema for creating an order."""

    source_channel: str = Field(default="MANUAL", max_length=100)
    external_id: Optional[str] = Field(None, max_length=255, description="External system ID for dedup")


class OrderUpdate(BaseModel):
    """Schema for updating an order."""

    customer_name: Optional[str] = Field(None, min_length=2, max_length=255)
    customer_phone: Optional[str] = Field(None, max_length=50)
    address_text: Optional[str] = Field(None, min_length=5)
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    weight: Optional[float] = Field(None, ge=0.01, le=1000)
    volume: Optional[float] = Field(None, ge=0.001, le=100)
    priority: Optional[int] = Field(None, ge=1, le=10)
    time_window_start: Optional[datetime] = None
    time_window_end: Optional[datetime] = None
    status: Optional[OrderStatus] = None
    failure_reason: Optional[FailureReason] = None
    notes: Optional[str] = None


class OrderResponse(OrderBase, BaseSchema):
    """Schema for order response."""

    id: UUID
    source_channel: str
    external_id: Optional[str] = None
    status: OrderStatus
    failure_reason: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class OrderListResponse(BaseSchema):
    """Schema for paginated order list."""

    total: int
    items: list[OrderResponse]


class OrderCSVRow(BaseModel):
    """Schema for CSV row import."""

    customer_name: str
    customer_phone: Optional[str] = None
    address_text: str
    lat: float
    lon: float
    weight: float = 1.0
    volume: float = 0.01
    priority: int = 5
    time_window_start: datetime
    time_window_end: datetime
    external_id: Optional[str] = None
    notes: Optional[str] = None


class OrderBulkCreate(BaseModel):
    """Schema for bulk creating orders."""

    orders: list[OrderCreate]
    skip_dedup: bool = Field(False, description="Skip deduplication check")
