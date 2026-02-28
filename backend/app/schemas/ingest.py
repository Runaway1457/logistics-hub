"""
Pydantic schemas for Ingestion API.
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, Field


class IngestOrderRequest(BaseModel):
    """Order ingestion request."""
    customer_name: str = Field(..., min_length=1, max_length=255)
    address_text: str = Field(..., min_length=1)
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    time_window_start: datetime
    time_window_end: datetime
    weight: float = Field(1.0, ge=0)
    volume: float = Field(0.01, ge=0)
    priority: int = Field(5, ge=1, le=10)
    external_id: Optional[str] = Field(None, max_length=255)
    customer_phone: Optional[str] = Field(None, max_length=50)
    notes: Optional[str] = None
    skip_dedup: bool = False


class IngestBatchRequest(BaseModel):
    """Batch order ingestion request."""
    orders: List[IngestOrderRequest]
    source_channel: Optional[str] = "API"
    skip_dedup: bool = False


class IngestBatchResponse(BaseModel):
    """Batch ingestion response."""
    created_count: int
    duplicate_count: int
    order_ids: List[str]
    errors: List[Dict[str, Any]]


class IngestStatusResponse(BaseModel):
    """Ingestion status response."""
    by_channel: Dict[str, Dict[str, int]]
    total_pending: int
    total_assigned: int
    total_completed: int
