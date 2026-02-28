"""
Driver service for driver-specific operations.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.core.exceptions import NotFoundException, AuthorizationException
from app.core.logging import get_logger
from app.models.order import Order, OrderStatus, FailureReason
from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus, ExecutionEvent, GPSPing
from app.models.vehicle import Vehicle, VehicleStatus
from app.models.assignment import VehicleAssignment

logger = get_logger(__name__)


class DriverService:
    """Service for driver-specific operations."""

    def __init__(self, db: Session):
        self.db = db

    def get_driver_vehicle(self, user_id: UUID) -> Optional[Vehicle]:
        """Get the vehicle assigned to a driver."""
        assignment = self.db.query(VehicleAssignment).filter(
            and_(
                VehicleAssignment.user_id == user_id,
                VehicleAssignment.active == True
            )
        ).first()

        if assignment:
            return self.db.get(Vehicle, assignment.vehicle_id)
        return None

    def get_driver_route(self, user_id: UUID) -> Optional[dict]:
        """
        Get the current route for a driver.
        
        Returns only stops for the driver's assigned vehicle.
        """
        vehicle = self.get_driver_vehicle(user_id)
        if not vehicle:
            return None

        # Get active route plan
        active_plan = self.db.query(RoutePlan).filter(
            RoutePlan.status == RoutePlanStatus.ACTIVE
        ).first()

        if not active_plan:
            return None

        # Get stops for this vehicle only
        stops = self.db.query(RouteStop).filter(
            and_(
                RouteStop.route_plan_id == active_plan.id,
                RouteStop.vehicle_id == vehicle.id
            )
        ).order_by(RouteStop.sequence).all()

        stop_list = []
        for stop in stops:
            order = self.db.get(Order, stop.order_id)
            stop_list.append({
                "id": str(stop.id),
                "sequence": stop.sequence,
                "order_id": str(stop.order_id),
                "customer_name": order.customer_name if order else "Unknown",
                "customer_phone": order.customer_phone if order else None,
                "address": order.address_text if order else "Unknown",
                "lat": order.lat if order else 0,
                "lon": order.lon if order else 0,
                "time_window_start": order.time_window_start.isoformat() if order else None,
                "time_window_end": order.time_window_end.isoformat() if order else None,
                "planned_arrival": stop.planned_arrival.isoformat(),
                "planned_departure": stop.planned_departure.isoformat(),
                "status": stop.status.value,
                "frozen": stop.frozen,
                "actual_arrival": stop.actual_arrival.isoformat() if stop.actual_arrival else None,
                "actual_departure": stop.actual_departure.isoformat() if stop.actual_departure else None,
                "notes": stop.notes
            })

        return {
            "route_plan_id": str(active_plan.id),
            "vehicle_id": str(vehicle.id),
            "vehicle_name": vehicle.name,
            "vehicle_plate": vehicle.plate,
            "total_stops": len(stops),
            "completed_stops": sum(1 for s in stops if s.status == RouteStopStatus.DELIVERED),
            "pending_stops": sum(1 for s in stops if s.status == RouteStopStatus.PENDING),
            "stops": stop_list
        }

    def report_event(
        self,
        user_id: UUID,
        vehicle_id: UUID,
        event_type: str,
        order_id: Optional[UUID] = None,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        notes: Optional[str] = None,
        failure_reason: Optional[str] = None
    ) -> ExecutionEvent:
        """
        Report an execution event from a driver.
        
        Validates that the driver is assigned to the vehicle.
        """
        # Verify driver is assigned to vehicle
        assignment = self.db.query(VehicleAssignment).filter(
            and_(
                VehicleAssignment.user_id == user_id,
                VehicleAssignment.vehicle_id == vehicle_id,
                VehicleAssignment.active == True
            )
        ).first()

        if not assignment:
            raise AuthorizationException("Driver not assigned to this vehicle")

        # Get active route plan
        active_plan = self.db.query(RoutePlan).filter(
            RoutePlan.status == RoutePlanStatus.ACTIVE
        ).first()

        if not active_plan:
            raise NotFoundException("No active route plan")

        # Create execution event
        event = ExecutionEvent(
            route_plan_id=active_plan.id,
            vehicle_id=vehicle_id,
            order_id=order_id,
            event_type=event_type,
            lat=lat,
            lon=lon,
            notes=notes
        )
        self.db.add(event)

        # Update stop and order status based on event type
        if order_id and event_type in ("DELIVERED", "FAILED"):
            stop = self.db.query(RouteStop).filter(
                and_(
                    RouteStop.route_plan_id == active_plan.id,
                    RouteStop.order_id == order_id
                )
            ).first()

            if stop:
                order = self.db.get(Order, order_id)
                
                if event_type == "DELIVERED":
                    stop.status = RouteStopStatus.DELIVERED
                    stop.frozen = True
                    stop.actual_arrival = datetime.utcnow()
                    stop.actual_departure = datetime.utcnow()
                    if order:
                        order.status = OrderStatus.DELIVERED
                        
                elif event_type == "FAILED":
                    stop.status = RouteStopStatus.FAILED
                    stop.frozen = True
                    stop.actual_arrival = datetime.utcnow()
                    stop.actual_departure = datetime.utcnow()
                    stop.notes = failure_reason or notes or ""
                    if order:
                        order.status = OrderStatus.FAILED
                        order.failure_reason = failure_reason or FailureReason.OTHER.value

        # Handle ARRIVED event
        elif order_id and event_type == "ARRIVED":
            stop = self.db.query(RouteStop).filter(
                and_(
                    RouteStop.route_plan_id == active_plan.id,
                    RouteStop.order_id == order_id
                )
            ).first()

            if stop:
                stop.status = RouteStopStatus.IN_PROGRESS
                stop.frozen = True
                stop.actual_arrival = datetime.utcnow()
                
                order = self.db.get(Order, order_id)
                if order:
                    order.status = OrderStatus.IN_PROGRESS

        # Handle ROUTE_STARTED
        elif event_type == "ROUTE_STARTED":
            vehicle = self.db.get(Vehicle, vehicle_id)
            if vehicle:
                vehicle.status = VehicleStatus.ON_ROUTE

        self.db.commit()
        self.db.refresh(event)

        logger.info(
            f"DRIVER_EVENT: user={user_id}, vehicle={vehicle_id}, type={event_type}",
            extra={"event_id": str(event.id), "order_id": str(order_id) if order_id else None}
        )

        return event

    def send_gps_ping(
        self,
        user_id: UUID,
        vehicle_id: UUID,
        lat: float,
        lon: float,
        speed: Optional[float] = None,
        heading: Optional[float] = None
    ) -> GPSPing:
        """
        Send GPS ping from driver app.
        
        Validates driver is assigned to vehicle.
        """
        # Verify assignment
        assignment = self.db.query(VehicleAssignment).filter(
            and_(
                VehicleAssignment.user_id == user_id,
                VehicleAssignment.vehicle_id == vehicle_id,
                VehicleAssignment.active == True
            )
        ).first()

        if not assignment:
            raise AuthorizationException("Driver not assigned to this vehicle")

        # Create GPS ping
        ping = GPSPing(
            vehicle_id=vehicle_id,
            lat=lat,
            lon=lon,
            speed=speed,
            heading=heading
        )
        self.db.add(ping)

        # Update vehicle current location
        vehicle = self.db.get(Vehicle, vehicle_id)
        if vehicle:
            vehicle.current_lat = lat
            vehicle.current_lon = lon

        self.db.commit()
        self.db.refresh(ping)

        return ping

    def start_route(self, user_id: UUID, vehicle_id: UUID) -> dict:
        """
        Start route for a driver.
        
        Sets vehicle to ON_ROUTE and creates ROUTE_STARTED event.
        """
        return self.report_event(
            user_id=user_id,
            vehicle_id=vehicle_id,
            event_type="ROUTE_STARTED"
        )

    def complete_stop(
        self,
        user_id: UUID,
        vehicle_id: UUID,
        order_id: UUID,
        success: bool,
        notes: Optional[str] = None,
        failure_reason: Optional[str] = None
    ) -> ExecutionEvent:
        """
        Complete a delivery stop.
        
        Args:
            user_id: Driver user ID
            vehicle_id: Vehicle ID
            order_id: Order ID
            success: Whether delivery was successful
            notes: Additional notes
            failure_reason: Reason for failure if unsuccessful
        """
        event_type = "DELIVERED" if success else "FAILED"
        return self.report_event(
            user_id=user_id,
            vehicle_id=vehicle_id,
            order_id=order_id,
            event_type=event_type,
            notes=notes,
            failure_reason=failure_reason
        )
