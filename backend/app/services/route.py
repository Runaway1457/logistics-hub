"""
Route service for managing route plans and stops.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, func
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundException, ValidationException
from app.models.order import Order, OrderStatus
from app.models.route import (
    ExecutionEvent,
    GPSPing,
    RoutePlan,
    RoutePlanStatus,
    RouteStop,
    RouteStopStatus,
)
from app.models.vehicle import Vehicle, VehicleStatus
from app.schemas.route import ExecutionEventCreate, RoutePlanCreate
from app.schemas.vehicle import GPSPingCreate


class RouteService:
    """Service for route operations."""

    def __init__(self, db: Session):
        self.db = db

    # Route Plans
    def get_route_plan_by_id(self, route_plan_id: UUID) -> Optional[RoutePlan]:
        """Get route plan by ID."""
        return self.db.query(RoutePlan).filter(
            RoutePlan.id == route_plan_id
        ).first()

    def get_route_plan_with_stops(
        self,
        route_plan_id: UUID
    ) -> Optional[RoutePlan]:
        """Get route plan with all stops."""
        return self.db.query(RoutePlan).options(
            joinedload(RoutePlan.route_stops).joinedload(RouteStop.order),
            joinedload(RoutePlan.route_stops).joinedload(RouteStop.vehicle),
        ).filter(RoutePlan.id == route_plan_id).first()

    def get_route_plans(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[RoutePlanStatus] = None,
    ) -> tuple[list[RoutePlan], int]:
        """Get paginated list of route plans."""
        query = self.db.query(RoutePlan)

        if status:
            query = query.filter(RoutePlan.status == status)

        total = query.count()
        route_plans = query.order_by(RoutePlan.created_at.desc()).offset(skip).limit(limit).all()

        return route_plans, total

    def create_route_plan(
        self,
        algo_used: str,
        hub_lat: float,
        hub_lon: float,
    ) -> RoutePlan:
        """Create a new route plan."""
        route_plan = RoutePlan(
            algo_used=algo_used,
            hub_lat=hub_lat,
            hub_lon=hub_lon,
            status=RoutePlanStatus.PLANNED,
        )

        self.db.add(route_plan)
        self.db.commit()
        self.db.refresh(route_plan)

        return route_plan

    def update_route_plan(
        self,
        route_plan_id: UUID,
        **kwargs
    ) -> RoutePlan:
        """Update route plan."""
        route_plan = self.get_route_plan_by_id(route_plan_id)

        if not route_plan:
            raise NotFoundException("RoutePlan", str(route_plan_id))

        for key, value in kwargs.items():
            setattr(route_plan, key, value)

        self.db.commit()
        self.db.refresh(route_plan)

        return route_plan

    def activate_route_plan(self, route_plan_id: UUID) -> RoutePlan:
        """Activate a route plan for execution."""
        route_plan = self.get_route_plan_by_id(route_plan_id)

        if not route_plan:
            raise NotFoundException("RoutePlan", str(route_plan_id))

        if route_plan.status != RoutePlanStatus.PLANNED:
            raise ValidationException(
                f"Cannot activate route plan with status {route_plan.status}"
            )

        route_plan.status = RoutePlanStatus.ACTIVE

        # Update vehicle statuses
        vehicle_ids = set(
            stop.vehicle_id for stop in route_plan.route_stops
        )
        for vehicle_id in vehicle_ids:
            vehicle = self.db.query(Vehicle).get(vehicle_id)
            if vehicle:
                vehicle.status = VehicleStatus.ON_ROUTE

        # Update order statuses
        order_ids = set(
            stop.order_id for stop in route_plan.route_stops
        )
        for order_id in order_ids:
            order = self.db.query(Order).get(order_id)
            if order:
                order.status = OrderStatus.ASSIGNED

        self.db.commit()
        self.db.refresh(route_plan)

        return route_plan

    # Route Stops
    def create_route_stop(
        self,
        route_plan_id: UUID,
        vehicle_id: UUID,
        order_id: UUID,
        sequence: int,
        planned_arrival: datetime,
        planned_departure: datetime,
        planned_distance_from_prev_km: float,
        planned_travel_time_sec: int,
    ) -> RouteStop:
        """Create a route stop."""
        stop = RouteStop(
            route_plan_id=route_plan_id,
            vehicle_id=vehicle_id,
            order_id=order_id,
            sequence=sequence,
            planned_arrival=planned_arrival,
            planned_departure=planned_departure,
            planned_distance_from_prev_km=planned_distance_from_prev_km,
            planned_travel_time_sec=planned_travel_time_sec,
            status=RouteStopStatus.PENDING,
            frozen=False,
        )

        self.db.add(stop)
        self.db.commit()
        self.db.refresh(stop)

        return stop

    def get_stops_by_route_plan(self, route_plan_id: UUID) -> list[RouteStop]:
        """Get all stops for a route plan."""
        return self.db.query(RouteStop).options(
            joinedload(RouteStop.order),
            joinedload(RouteStop.vehicle),
        ).filter(
            RouteStop.route_plan_id == route_plan_id
        ).order_by(RouteStop.vehicle_id, RouteStop.sequence).all()

    def get_stops_by_vehicle(
        self,
        route_plan_id: UUID,
        vehicle_id: UUID
    ) -> list[RouteStop]:
        """Get stops for a specific vehicle in a route plan."""
        return self.db.query(RouteStop).options(
            joinedload(RouteStop.order),
        ).filter(
            and_(
                RouteStop.route_plan_id == route_plan_id,
                RouteStop.vehicle_id == vehicle_id
            )
        ).order_by(RouteStop.sequence).all()

    def update_stop_status(
        self,
        stop_id: UUID,
        status: RouteStopStatus,
        actual_arrival: Optional[datetime] = None,
        actual_departure: Optional[datetime] = None,
        notes: Optional[str] = None,
    ) -> RouteStop:
        """Update route stop status."""
        stop = self.db.query(RouteStop).get(stop_id)

        if not stop:
            raise NotFoundException("RouteStop", str(stop_id))

        stop.status = status

        if actual_arrival:
            stop.actual_arrival = actual_arrival
        if actual_departure:
            stop.actual_departure = actual_departure
        if notes:
            stop.notes = notes

        # Freeze stops that are in progress or completed
        if status in (RouteStopStatus.IN_PROGRESS, RouteStopStatus.DELIVERED, RouteStopStatus.FAILED):
            stop.frozen = True

        self.db.commit()
        self.db.refresh(stop)

        return stop

    def freeze_stops(self, stop_ids: list[UUID]) -> None:
        """Freeze multiple stops."""
        self.db.query(RouteStop).filter(
            RouteStop.id.in_(stop_ids)
        ).update({"frozen": True}, synchronize_session=False)
        self.db.commit()

    # Execution Events
    def create_execution_event(
        self,
        route_plan_id: UUID,
        event_data: ExecutionEventCreate
    ) -> ExecutionEvent:
        """Create an execution event."""
        event = ExecutionEvent(
            route_plan_id=route_plan_id,
            vehicle_id=event_data.vehicle_id,
            order_id=event_data.order_id,
            event_type=event_data.event_type,
            lat=event_data.lat,
            lon=event_data.lon,
            notes=event_data.notes,
        )

        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        return event

    def process_event(self, route_plan_id: UUID, event_data: ExecutionEventCreate) -> dict:
        """Process an execution event and update related entities."""
        from app.core.logging import get_logger
        logger = get_logger(__name__)

        # Create the event
        event = self.create_execution_event(route_plan_id, event_data)

        # Update related entities based on event type
        if event_data.event_type == "ROUTE_STARTED":
            # Update vehicle status
            vehicle = self.db.query(Vehicle).get(event_data.vehicle_id)
            if vehicle:
                vehicle.status = VehicleStatus.ON_ROUTE
                if event_data.lat:
                    vehicle.current_lat = event_data.lat
                if event_data.lon:
                    vehicle.current_lon = event_data.lon

        elif event_data.event_type == "ARRIVED":
            if event_data.order_id:
                # Find and update the route stop
                stop = self.db.query(RouteStop).filter(
                    and_(
                        RouteStop.route_plan_id == route_plan_id,
                        RouteStop.order_id == event_data.order_id
                    )
                ).first()
                if stop:
                    self.update_stop_status(
                        stop.id,
                        RouteStopStatus.IN_PROGRESS,
                        actual_arrival=datetime.utcnow()
                    )

                # Update order status
                order = self.db.query(Order).get(event_data.order_id)
                if order:
                    order.status = OrderStatus.IN_PROGRESS

        elif event_data.event_type == "DELIVERED":
            if event_data.order_id:
                # Update route stop
                stop = self.db.query(RouteStop).filter(
                    and_(
                        RouteStop.route_plan_id == route_plan_id,
                        RouteStop.order_id == event_data.order_id
                    )
                ).first()
                if stop:
                    self.update_stop_status(
                        stop.id,
                        RouteStopStatus.DELIVERED,
                        actual_departure=datetime.utcnow(),
                        notes=event_data.notes
                    )

                # Update order status
                order = self.db.query(Order).get(event_data.order_id)
                if order:
                    order.status = OrderStatus.DELIVERED

        elif event_data.event_type == "FAILED":
            if event_data.order_id:
                # Update route stop
                stop = self.db.query(RouteStop).filter(
                    and_(
                        RouteStop.route_plan_id == route_plan_id,
                        RouteStop.order_id == event_data.order_id
                    )
                ).first()
                if stop:
                    self.update_stop_status(
                        stop.id,
                        RouteStopStatus.FAILED,
                        actual_departure=datetime.utcnow(),
                        notes=event_data.notes
                    )

                # Update order status
                order = self.db.query(Order).get(event_data.order_id)
                if order:
                    order.status = OrderStatus.FAILED

        self.db.commit()

        logger.info(
            f"Processed event {event_data.event_type} for route {route_plan_id}"
        )

        return {
            "event_id": str(event.id),
            "processed": True,
        }

    # GPS Pings
    def create_gps_ping(self, ping_data: GPSPingCreate) -> GPSPing:
        """Create a GPS ping."""
        ping = GPSPing(
            vehicle_id=ping_data.vehicle_id,
            lat=ping_data.lat,
            lon=ping_data.lon,
            speed=ping_data.speed,
            heading=ping_data.heading,
        )

        self.db.add(ping)

        # Update vehicle current location
        vehicle = self.db.query(Vehicle).get(ping_data.vehicle_id)
        if vehicle:
            vehicle.current_lat = ping_data.lat
            vehicle.current_lon = ping_data.lon

        self.db.commit()
        self.db.refresh(ping)

        return ping

    def get_gps_history(
        self,
        vehicle_id: UUID,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> list[GPSPing]:
        """Get GPS history for a vehicle."""
        query = self.db.query(GPSPing).filter(
            GPSPing.vehicle_id == vehicle_id
        )

        if start_time:
            query = query.filter(GPSPing.ts >= start_time)
        if end_time:
            query = query.filter(GPSPing.ts <= end_time)

        return query.order_by(GPSPing.ts).all()

    # Reoptimization support
    def get_frozen_stops(self, route_plan_id: UUID) -> list[RouteStop]:
        """Get frozen stops for a route plan."""
        return self.db.query(RouteStop).filter(
            and_(
                RouteStop.route_plan_id == route_plan_id,
                RouteStop.frozen == True
            )
        ).all()

    def get_pending_stops(self, route_plan_id: UUID) -> list[RouteStop]:
        """Get pending (non-frozen) stops for a route plan."""
        return self.db.query(RouteStop).filter(
            and_(
                RouteStop.route_plan_id == route_plan_id,
                RouteStop.frozen == False,
                RouteStop.status == RouteStopStatus.PENDING
            )
        ).all()

    def delete_pending_stops(self, route_plan_id: UUID) -> int:
        """Delete all pending stops for reoptimization."""
        deleted = self.db.query(RouteStop).filter(
            and_(
                RouteStop.route_plan_id == route_plan_id,
                RouteStop.frozen == False,
                RouteStop.status == RouteStopStatus.PENDING
            )
        ).delete()
        self.db.commit()
        return deleted
