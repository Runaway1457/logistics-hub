"""
Ingestion API endpoints for multi-channel order intake.
"""
from datetime import datetime
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, UploadFile, File
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
import csv
import io

from app.core.database import get_db
from app.api.deps import get_current_user, require_role
from app.models.user import User
from app.schemas.order import OrderResponse, OrderCreate
from app.schemas.ingest import (
    IngestOrderRequest,
    IngestBatchRequest,
    IngestBatchResponse,
    IngestStatusResponse
)
from app.services.ingestion import IngestionService

router = APIRouter(prefix="/ingest", tags=["Ingestion"])
security = HTTPBearer()


@router.post("/{channel}", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def ingest_order(
    channel: str,
    order_data: IngestOrderRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_role("dispatcher")),
    db: Session = Depends(get_db)
):
    """
    Ingest a single order from a specific channel.
    
    Channels: ECOM, B2B, MARKETPLACE, API, CSV
    
    Supports deduplication via external_id.
    """
    ingestion_service = IngestionService(db)
    
    order, is_new = ingestion_service.ingest_order(
        customer_name=order_data.customer_name,
        address_text=order_data.address_text,
        lat=order_data.lat,
        lon=order_data.lon,
        time_window_start=order_data.time_window_start,
        time_window_end=order_data.time_window_end,
        weight=order_data.weight,
        volume=order_data.volume,
        priority=order_data.priority,
        source_channel=channel.upper(),
        external_id=order_data.external_id,
        customer_phone=order_data.customer_phone,
        notes=order_data.notes,
        skip_dedup=order_data.skip_dedup,
        background_tasks=background_tasks
    )
    
    if not is_new:
        return OrderResponse(
            **{k: v for k, v in order.__dict__.items() if not k.startswith('_')},
            message="Duplicate order - existing order returned"
        )
    
    return OrderResponse.model_validate(order)


@router.post("/batch", response_model=IngestBatchResponse, status_code=status.HTTP_201_CREATED)
async def ingest_batch(
    batch_data: IngestBatchRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_role("dispatcher")),
    db: Session = Depends(get_db)
):
    """
    Ingest multiple orders at once.
    
    Returns count of created and duplicate orders.
    """
    ingestion_service = IngestionService(db)
    
    orders_list = [order.model_dump() for order in batch_data.orders]
    
    result = ingestion_service.ingest_batch(
        orders=orders_list,
        source_channel=batch_data.source_channel or "API",
        skip_dedup=batch_data.skip_dedup,
        background_tasks=background_tasks
    )
    
    return IngestBatchResponse(
        created_count=result["created_count"],
        duplicate_count=result["duplicate_count"],
        order_ids=result["order_ids"],
        errors=result["errors"]
    )


@router.post("/upload", response_model=IngestBatchResponse, status_code=status.HTTP_201_CREATED)
async def upload_orders_csv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    channel: str = "CSV",
    current_user: User = Depends(require_role("dispatcher")),
    db: Session = Depends(get_db)
):
    """
    Upload orders via CSV file.
    
    Expected columns:
    - customer_name, address_text, lat, lon
    - time_window_start, time_window_end (ISO format)
    - weight, volume, priority (optional)
    - external_id, customer_phone, notes (optional)
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be CSV format"
        )
    
    content = await file.read()
    try:
        csv_file = io.StringIO(content.decode('utf-8'))
        reader = csv.DictReader(csv_file)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error reading CSV: {str(e)}"
        )
    
    orders = []
    for i, row in enumerate(reader):
        try:
            order = {
                "customer_name": row.get("customer_name", f"Customer {i+1}"),
                "address_text": row.get("address_text", "Unknown"),
                "lat": float(row.get("lat", 0)),
                "lon": float(row.get("lon", 0)),
                "time_window_start": datetime.fromisoformat(row.get("time_window_start", datetime.utcnow().isoformat())),
                "time_window_end": datetime.fromisoformat(row.get("time_window_end", (datetime.utcnow() + __import__('datetime').timedelta(hours=4)).isoformat())),
                "weight": float(row.get("weight", 1.0)),
                "volume": float(row.get("volume", 0.01)),
                "priority": int(row.get("priority", 5)),
                "external_id": row.get("external_id"),
                "customer_phone": row.get("customer_phone"),
                "notes": row.get("notes")
            }
            orders.append(order)
        except Exception as e:
            continue  # Skip invalid rows
    
    ingestion_service = IngestionService(db)
    result = ingestion_service.ingest_batch(
        orders=orders,
        source_channel=channel,
        background_tasks=background_tasks
    )
    
    return IngestBatchResponse(
        created_count=result["created_count"],
        duplicate_count=result["duplicate_count"],
        order_ids=result["order_ids"],
        errors=result["errors"]
    )


@router.get("/status", response_model=IngestStatusResponse)
async def get_ingestion_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get ingestion statistics by channel.
    """
    ingestion_service = IngestionService(db)
    stats = ingestion_service.get_ingestion_stats()
    
    return IngestStatusResponse(
        by_channel=stats["by_channel"],
        total_pending=stats["total_pending"],
        total_assigned=stats["total_assigned"],
        total_completed=stats["total_completed"]
    )
