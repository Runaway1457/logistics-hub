"""
Vehicle endpoints.
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.vehicle import VehicleStatus, VehicleType
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.vehicle import (
    VehicleCreate,
    VehicleResponse,
    VehicleUpdate,
    GPSPingCreate,
    GPSPingResponse,
)
from app.services.vehicle import VehicleService
from app.services.route import RouteService
from app.api.v1.auth import get_current_user, get_current_dispatcher

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])


@router.get("", response_model=PaginatedResponse)
async def list_vehicles(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    status: Optional[VehicleStatus] = None,
    vehicle_type: Optional[VehicleType] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List vehicles with pagination and filters."""
    vehicle_service = VehicleService(db)
    vehicles, total = vehicle_service.get_list(
        skip=skip,
        limit=limit,
        status=status,
        vehicle_type=vehicle_type,
    )

    return PaginatedResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[VehicleResponse.model_validate(v) for v in vehicles],
    )


@router.post("", response_model=VehicleResponse, status_code=status.HTTP_201_CREATED)
async def create_vehicle(
    vehicle_data: VehicleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Create a new vehicle."""
    vehicle_service = VehicleService(db)

    try:
        vehicle = vehicle_service.create(vehicle_data)
        return VehicleResponse.model_validate(vehicle)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{vehicle_id}", response_model=VehicleResponse)
async def get_vehicle(
    vehicle_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get vehicle by ID."""
    vehicle_service = VehicleService(db)
    vehicle = vehicle_service.get_by_id(vehicle_id)

    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle not found: {vehicle_id}"
        )

    return VehicleResponse.model_validate(vehicle)


@router.put("/{vehicle_id}", response_model=VehicleResponse)
async def update_vehicle(
    vehicle_id: UUID,
    vehicle_data: VehicleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Update a vehicle."""
    vehicle_service = VehicleService(db)

    try:
        vehicle = vehicle_service.update(vehicle_id, vehicle_data)
        return VehicleResponse.model_validate(vehicle)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{vehicle_id}", response_model=MessageResponse)
async def delete_vehicle(
    vehicle_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Delete a vehicle."""
    vehicle_service = VehicleService(db)

    try:
        vehicle_service.delete(vehicle_id)
        return MessageResponse(message=f"Vehicle {vehicle_id} deleted")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/stats/summary", response_model=dict)
async def get_vehicle_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get vehicle statistics."""
    vehicle_service = VehicleService(db)
    return vehicle_service.get_stats()


@router.post("/gps/ping", response_model=GPSPingResponse, status_code=status.HTTP_201_CREATED)
async def create_gps_ping(
    ping_data: GPSPingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a GPS ping for vehicle tracking."""
    route_service = RouteService(db)

    try:
        ping = route_service.create_gps_ping(ping_data)
        return GPSPingResponse.model_validate(ping)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
