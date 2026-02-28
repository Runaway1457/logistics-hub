"""
Driver API endpoints - scoped to driver's assigned vehicle.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.deps import get_current_user, get_current_driver
from app.models.user import User
from app.models.order import FailureReason
from app.schemas.route import RouteStopResponse
from app.schemas.driver import (
    DriverRouteResponse,
    DriverEventRequest,
    DriverEventResponse,
    GPSPingRequest,
    GPSPingResponse,
    CompleteStopRequest
)
from app.services.driver import DriverService

router = APIRouter(prefix="/driver", tags=["Driver"])
security = HTTPBearer()


@router.get("/me/route", response_model=DriverRouteResponse)
async def get_my_route(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get the current route for the logged-in driver.
    
    Returns only stops for the driver's assigned vehicle.
    """
    driver_service = DriverService(db)
    route = driver_service.get_driver_route(current_user.id)
    
    if not route:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active route found for your vehicle"
        )
    
    return route


@router.post("/me/events", response_model=DriverEventResponse, status_code=status.HTTP_201_CREATED)
async def create_driver_event(
    event_data: DriverEventRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create an execution event from the driver app.
    
    Validates that the driver is assigned to the specified vehicle.
    """
    driver_service = DriverService(db)
    
    try:
        event = driver_service.report_event(
            user_id=current_user.id,
            vehicle_id=event_data.vehicle_id,
            order_id=event_data.order_id,
            event_type=event_data.event_type,
            lat=event_data.lat,
            lon=event_data.lon,
            notes=event_data.notes
        )
        
        return DriverEventResponse(
            id=event.id,
            route_plan_id=event.route_plan_id,
            vehicle_id=event.vehicle_id,
            order_id=event.order_id,
            event_type=event.event_type,
            ts=event.ts,
            lat=event.lat,
            lon=event.lon,
            notes=event.notes
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )


@router.post("/me/gps", response_model=GPSPingResponse, status_code=status.HTTP_201_CREATED)
async def send_gps_ping(
    ping_data: GPSPingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Send GPS ping from driver app.
    
    Updates vehicle's current location.
    """
    driver_service = DriverService(db)
    
    try:
        ping = driver_service.send_gps_ping(
            user_id=current_user.id,
            vehicle_id=ping_data.vehicle_id,
            lat=ping_data.lat,
            lon=ping_data.lon,
            speed=ping_data.speed,
            heading=ping_data.heading
        )
        
        return GPSPingResponse(
            id=ping.id,
            vehicle_id=ping.vehicle_id,
            ts=ping.ts,
            lat=ping.lat,
            lon=ping.lon,
            speed=ping.speed
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )


@router.post("/me/start-route", status_code=status.HTTP_200_OK)
async def start_route(
    vehicle_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Start the route for the driver.
    
    Sets vehicle to ON_ROUTE status.
    """
    driver_service = DriverService(db)
    
    try:
        result = driver_service.start_route(
            user_id=current_user.id,
            vehicle_id=vehicle_id
        )
        return {"status": "started", "event_id": str(result["id"])}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )


@router.post("/me/complete-stop", status_code=status.HTTP_200_OK)
async def complete_stop(
    data: CompleteStopRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Complete a delivery stop.
    
    Updates stop and order status.
    """
    driver_service = DriverService(db)
    
    try:
        event = driver_service.complete_stop(
            user_id=current_user.id,
            vehicle_id=data.vehicle_id,
            order_id=data.order_id,
            success=data.success,
            notes=data.notes,
            failure_reason=data.failure_reason
        )
        
        return {
            "status": "completed",
            "event_id": str(event.id),
            "success": data.success
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
