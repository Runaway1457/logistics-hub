"""
Order endpoints.
"""
import csv
import io
from typing import Annotated, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.order import OrderStatus
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.order import (
    OrderCreate,
    OrderResponse,
    OrderUpdate,
)
from app.services.order import OrderService
from app.api.v1.auth import get_current_user, get_current_dispatcher

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get("", response_model=PaginatedResponse)
async def list_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[OrderStatus] = None,
    priority_min: Optional[int] = Query(None, ge=1, le=10),
    priority_max: Optional[int] = Query(None, ge=1, le=10),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List orders with pagination and filters."""
    order_service = OrderService(db)
    orders, total = order_service.get_list(
        skip=skip,
        limit=limit,
        status=status,
        priority_min=priority_min,
        priority_max=priority_max,
    )

    return PaginatedResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[OrderResponse.model_validate(o) for o in orders],
    )


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    order_data: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Create a new order."""
    order_service = OrderService(db)
    order = order_service.create(order_data)
    return OrderResponse.model_validate(order)


@router.post("/upload", response_model=MessageResponse)
async def upload_orders_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Upload orders from CSV file.

    CSV columns: customer_name, customer_phone, address_text, lat, lon,
                 weight, volume, priority, time_window_start, time_window_end, notes
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a CSV"
        )

    content = await file.read()
    csv_content = content.decode('utf-8')

    order_service = OrderService(db)

    try:
        orders = order_service.import_csv(csv_content)
        return MessageResponse(
            message=f"Successfully imported {len(orders)} orders",
            detail=f"Source: {file.filename}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error parsing CSV: {str(e)}"
        )


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get order by ID."""
    order_service = OrderService(db)
    order = order_service.get_by_id(order_id)

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order not found: {order_id}"
        )

    return OrderResponse.model_validate(order)


@router.put("/{order_id}", response_model=OrderResponse)
async def update_order(
    order_id: UUID,
    order_data: OrderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Update an order."""
    order_service = OrderService(db)

    try:
        order = order_service.update(order_id, order_data)
        return OrderResponse.model_validate(order)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{order_id}", response_model=MessageResponse)
async def delete_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Delete an order."""
    order_service = OrderService(db)

    try:
        order_service.delete(order_id)
        return MessageResponse(message=f"Order {order_id} deleted")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/stats/summary", response_model=dict)
async def get_order_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get order statistics."""
    order_service = OrderService(db)
    return order_service.get_stats()
