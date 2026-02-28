"""
Route optimization and execution endpoints.
"""
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.route import (
    ExecutionEventCreate,
    ExecutionEventResponse,
    OptimizeRequest,
    OptimizeResponse,
    RoutePlanResponse,
    RoutePlanWithStops,
    RoutesByVehicle,
)
from app.services.route import RouteService
from app.services.optimization import OptimizationService
from app.api.v1.auth import get_current_user, get_current_dispatcher, get_current_driver

router = APIRouter(prefix="/routes", tags=["Routes & Optimization"])


@router.post("/optimize/run", response_model=OptimizeResponse)
async def run_optimization(
    request: OptimizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Run route optimization.

    - order_ids: Specific orders to optimize (None = all pending)
    - vehicle_ids: Specific vehicles to use (None = all available)
    - algo: 'heuristic' or 'ortools'
    - reoptimize: Reoptimize existing active plan
    """
    optimization_service = OptimizationService(db)

    try:
        result = optimization_service.run_optimization(
            order_ids=request.order_ids,
            vehicle_ids=request.vehicle_ids,
            algorithm=request.algo,
            reoptimize=request.reoptimize,
        )
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("", response_model=PaginatedResponse)
async def list_route_plans(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List route plans."""
    route_service = RouteService(db)
    plans, total = route_service.get_route_plans(skip=skip, limit=limit)

    return PaginatedResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[RoutePlanResponse.model_validate(p) for p in plans],
    )


@router.get("/active", response_model=Optional[RoutesByVehicle])
async def get_active_route(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get currently active route plan with routes by vehicle."""
    from app.models.route import RoutePlanStatus

    route_service = RouteService(db)
    optimization_service = OptimizationService(db)

    # Find active plan
    plans, _ = route_service.get_route_plans(limit=1, status=RoutePlanStatus.ACTIVE)

    if not plans:
        return None

    return optimization_service.get_routes_by_vehicle(plans[0].id)


@router.get("/{route_plan_id}", response_model=RoutesByVehicle)
async def get_route_plan(
    route_plan_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get route plan details with routes grouped by vehicle."""
    optimization_service = OptimizationService(db)
    result = optimization_service.get_routes_by_vehicle(route_plan_id)

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Route plan not found: {route_plan_id}"
        )

    return result


@router.post("/{route_plan_id}/activate", response_model=MessageResponse)
async def activate_route_plan(
    route_plan_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_dispatcher),
):
    """Activate a route plan for execution."""
    route_service = RouteService(db)

    try:
        route_service.activate_route_plan(route_plan_id)
        return MessageResponse(message=f"Route plan {route_plan_id} activated")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/{route_plan_id}/events", response_model=ExecutionEventResponse, status_code=status.HTTP_201_CREATED)
async def create_execution_event(
    route_plan_id: UUID,
    event_data: ExecutionEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_driver),
):
    """Create an execution event.

    Event types:
    - ROUTE_STARTED: Vehicle starts the route
    - ARRIVED: Vehicle arrived at stop
    - DELIVERED: Delivery completed
    - FAILED: Delivery failed
    - NOTE: General note/observation
    """
    from app.models.route import ExecutionEvent

    route_service = RouteService(db)

    try:
        result = route_service.process_event(route_plan_id, event_data)
        # Buscar o evento criado usando Session.get (SQLAlchemy 2)
        event = db.get(ExecutionEvent, result["event_id"])
        if not event:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Event created but not found"
            )
        return ExecutionEventResponse.model_validate(event)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{route_plan_id}/events", response_model=list[ExecutionEventResponse])
async def list_execution_events(
    route_plan_id: UUID,
    vehicle_id: Optional[UUID] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List execution events for a route plan."""
    from app.models.route import ExecutionEvent
    from sqlalchemy import and_

    query = db.query(ExecutionEvent).filter(
        ExecutionEvent.route_plan_id == route_plan_id
    )

    if vehicle_id:
        query = query.filter(ExecutionEvent.vehicle_id == vehicle_id)

    events = query.order_by(ExecutionEvent.ts.desc()).limit(limit).all()

    return [ExecutionEventResponse.model_validate(e) for e in events]
