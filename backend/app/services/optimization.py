"""
Optimization service that coordinates the optimization process.
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import OptimizationException, ValidationException
from app.core.logging import get_logger
from app.models.order import Order, OrderStatus
from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus
from app.models.vehicle import Vehicle, VehicleStatus
from app.optimizers import (
    get_optimizer,
    create_order_info,
    create_vehicle_info,
    Location,
    RouteStopInfo,
)
from app.schemas.route import OptimizeResponse

logger = get_logger(__name__)


class OptimizationService:
    """Service for running route optimization."""

    def __init__(self, db: Session):
        self.db = db

    def run_optimization(
        self,
        order_ids: Optional[list[UUID]] = None,
        vehicle_ids: Optional[list[UUID]] = None,
        algorithm: str = "heuristic",
        reoptimize: bool = False,
    ) -> OptimizeResponse:
        """
        Run route optimization.

        Args:
            order_ids: Specific orders to optimize (None = all pending)
            vehicle_ids: Specific vehicles to use (None = all available)
            algorithm: Optimization algorithm to use
            reoptimize: Whether this is a reoptimization of an existing plan

        Returns:
            OptimizeResponse with route plan details
        """
        logger.info(f"Starting optimization: algo={algorithm}, reoptimize={reoptimize}")

        # Get hub location
        hub = Location(lat=settings.hub_lat, lon=settings.hub_lon)

        # Identify active plan for reoptimization
        active_plan = None
        editable_stop_order_ids = set()  # Orders that have editable stops in active plan
        
        if reoptimize:
            active_plan = self.db.query(RoutePlan).filter(
                RoutePlan.status == RoutePlanStatus.ACTIVE
            ).first()
            
            if not active_plan:
                logger.warning("Reoptimize requested but no active plan found, creating new plan")
                reoptimize = False
            else:
                # Find orders with editable stops (frozen=False, status=PENDING) in active plan
                editable_stops = self.db.query(RouteStop).filter(
                    RouteStop.route_plan_id == active_plan.id,
                    RouteStop.frozen == False,
                    RouteStop.status == RouteStopStatus.PENDING
                ).all()
                editable_stop_order_ids = {stop.order_id for stop in editable_stops}
                logger.info(f"Found {len(editable_stop_order_ids)} orders with editable stops in active plan")

        # Build candidate order set
        # A) New PENDING orders (not in any plan or not in active plan's stops)
        pending_orders_query = self.db.query(Order).filter(
            Order.status == OrderStatus.PENDING
        )
        if order_ids:
            pending_orders_query = pending_orders_query.filter(Order.id.in_(order_ids))
        pending_orders = pending_orders_query.all()
        pending_order_ids = {o.id for o in pending_orders}
        
        # B) Orders with editable stops in active plan (may be ASSIGNED but still editable)
        editable_orders = []
        if editable_stop_order_ids:
            editable_orders = self.db.query(Order).filter(
                Order.id.in_(editable_stop_order_ids)
            ).all()
            logger.info(f"Found {len(editable_orders)} editable orders from active plan")

        # Combine: new pending orders + editable orders from active plan
        # Use dict to deduplicate by id
        all_candidate_orders = {o.id: o for o in pending_orders}
        for o in editable_orders:
            if o.id not in all_candidate_orders:
                all_candidate_orders[o.id] = o
        
        orders = list(all_candidate_orders.values())
        candidate_order_ids = set(all_candidate_orders.keys())

        if not orders:
            raise ValidationException("No orders to optimize")

        # Get vehicles - include both available and on_route (for reoptimization)
        v_query = self.db.query(Vehicle)
        if reoptimize and active_plan:
            # For reoptimization, include vehicles from active plan
            vehicle_ids_in_plan = {stop.vehicle_id for stop in active_plan.route_stops}
            v_query = v_query.filter(
                (Vehicle.status == VehicleStatus.AVAILABLE) |
                (Vehicle.id.in_(vehicle_ids_in_plan))
            )
        else:
            v_query = v_query.filter(Vehicle.status == VehicleStatus.AVAILABLE)
        
        if vehicle_ids:
            v_query = v_query.filter(Vehicle.id.in_(vehicle_ids))

        vehicles = v_query.all()

        if not vehicles:
            raise ValidationException("No available vehicles for optimization")

        # Get optimizer
        optimizer = get_optimizer(algorithm)

        # Get frozen stops if reoptimizing
        frozen_stops = []
        if reoptimize and active_plan:
            frozen_stops_db = self.db.query(RouteStop).filter(
                RouteStop.route_plan_id == active_plan.id,
                RouteStop.frozen == True
            ).all()

            # Build RouteStopInfo with location data and weight/volume for capacity tracking
            frozen_stops = []
            for stop in frozen_stops_db:
                order = self.db.query(Order).get(stop.order_id)
                frozen_stops.append(
                    RouteStopInfo(
                        order_id=stop.order_id,
                        vehicle_id=stop.vehicle_id,
                        sequence=stop.sequence,
                        planned_arrival=stop.planned_arrival,
                        planned_departure=stop.planned_departure,
                        distance_from_prev_km=stop.planned_distance_from_prev_km,
                        travel_time_sec=stop.planned_travel_time_sec,
                        frozen=True,
                        location=Location(lat=order.lat, lon=order.lon) if order else None,
                        weight=order.weight if order else 0.0,
                        volume=order.volume if order else 0.0,
                    )
                )

        # Prepare optimizer inputs
        order_infos = [create_order_info(o) for o in orders]
        vehicle_infos = [create_vehicle_info(v) for v in vehicles]

        # Run optimization
        start_time = datetime.utcnow()
        result = optimizer.optimize(
            orders=order_infos,
            vehicles=vehicle_infos,
            hub=hub,
            start_time=start_time,
            frozen_stops=frozen_stops if reoptimize else None,
        )

        if not result.success:
            raise OptimizationException(
                f"Optimization failed: {result.error_message}"
            )

        # Determine which orders were assigned in the result
        assigned_order_ids = set()
        for vehicle_route in result.routes:
            for stop in vehicle_route.stops:
                assigned_order_ids.add(stop.order_id)
        
        unassigned_order_ids = candidate_order_ids - assigned_order_ids

        # Create or update route plan
        if reoptimize and active_plan:
            route_plan = active_plan
            
            # Reset status of orders whose stops will be deleted
            orders_to_reset = self.db.query(Order).filter(
                Order.id.in_(editable_stop_order_ids)
            ).all()
            for order in orders_to_reset:
                if order.id in unassigned_order_ids:
                    order.status = OrderStatus.PENDING
                else:
                    order.status = OrderStatus.ASSIGNED
            
            # Delete editable (non-frozen) pending stops
            self.db.query(RouteStop).filter(
                RouteStop.route_plan_id == route_plan.id,
                RouteStop.frozen == False,
                RouteStop.status == RouteStopStatus.PENDING
            ).delete()
            logger.info(f"Deleted editable stops from active plan, {len(editable_stop_order_ids)} orders to reassign")
        else:
            route_plan = RoutePlan(
                algo_used=result.algorithm,
                hub_lat=hub.lat,
                hub_lon=hub.lon,
                status=RoutePlanStatus.PLANNED,
            )
            self.db.add(route_plan)

        self.db.flush()  # Get route_plan.id

        # Create route stops from result
        for vehicle_route in result.routes:
            for stop in vehicle_route.stops:
                # Skip frozen stops - they already exist
                if stop.frozen:
                    continue
                    
                route_stop = RouteStop(
                    route_plan_id=route_plan.id,
                    vehicle_id=stop.vehicle_id,
                    order_id=stop.order_id,
                    sequence=stop.sequence,
                    planned_arrival=stop.planned_arrival,
                    planned_departure=stop.planned_departure,
                    planned_distance_from_prev_km=stop.distance_from_prev_km,
                    planned_travel_time_sec=stop.travel_time_sec,
                    frozen=False,
                )
                self.db.add(route_stop)

                # Update order status
                order = self.db.query(Order).get(stop.order_id)
                if order and order.status == OrderStatus.PENDING:
                    order.status = OrderStatus.ASSIGNED

        # Ensure all unassigned orders are set to PENDING
        for order_id in unassigned_order_ids:
            order = self.db.query(Order).get(order_id)
            if order and order.status not in (OrderStatus.DELIVERED, OrderStatus.FAILED, OrderStatus.IN_PROGRESS):
                order.status = OrderStatus.PENDING

        # Update route plan totals
        route_plan.total_distance_km = result.total_distance_km
        route_plan.total_time_sec = result.total_time_sec

        self.db.commit()
        self.db.refresh(route_plan)

        logger.info(
            f"Optimization complete: route_plan={route_plan.id}, "
            f"routes={len(result.routes)}, unassigned={len(unassigned_order_ids)}"
        )

        return OptimizeResponse(
            route_plan_id=route_plan.id,
            status=route_plan.status,
            algo_used=result.algorithm,
            total_stops=sum(len(r.stops) for r in result.routes),
            total_vehicles_used=len(result.routes),
            total_distance_km=result.total_distance_km,
            total_time_sec=result.total_time_sec,
            unassigned_orders=list(unassigned_order_ids),
        )

    def check_reoptimize_needed(self, threshold: Optional[float] = None) -> bool:
        """
        Check if reoptimization would provide significant improvement.

        Args:
            threshold: Minimum improvement threshold (default from settings)

        Returns:
            True if reoptimization is recommended
        """
        threshold = threshold or settings.reoptimize_threshold

        # Get active route plan
        active_plan = self.db.query(RoutePlan).filter(
            RoutePlan.status == RoutePlanStatus.ACTIVE
        ).first()

        if not active_plan:
            return False

        # Count editable (non-frozen, PENDING) stops in active plan
        editable_stops_count = self.db.query(RouteStop).filter(
            RouteStop.route_plan_id == active_plan.id,
            RouteStop.frozen == False,
            RouteStop.status == RouteStopStatus.PENDING
        ).count()

        # Count new pending orders (not yet in any plan)
        new_pending_count = self.db.query(Order).filter(
            Order.status == OrderStatus.PENDING
        ).count()

        # If there are new pending orders and either:
        # 1. No editable stops but new orders exist (need to add to plan)
        # 2. Ratio of new orders to editable stops exceeds threshold
        if new_pending_count > 0:
            if editable_stops_count == 0:
                return True  # Need to add new orders to plan
            if new_pending_count > editable_stops_count * threshold:
                logger.info(
                    f"Reoptimization recommended: {new_pending_count} new pending orders, "
                    f"{editable_stops_count} editable stops, threshold={threshold}"
                )
                return True

        return False

    def get_routes_by_vehicle(
        self,
        route_plan_id: UUID
    ) -> dict:
        """Get routes grouped by vehicle for a route plan."""
        from app.services.route import RouteService
        route_service = RouteService(self.db)

        route_plan = route_service.get_route_plan_with_stops(route_plan_id)

        if not route_plan:
            return None

        # Group stops by vehicle
        vehicle_routes = {}
        for stop in route_plan.route_stops:
            if stop.vehicle_id not in vehicle_routes:
                vehicle_routes[stop.vehicle_id] = {
                    "vehicle_id": stop.vehicle_id,
                    "vehicle_name": stop.vehicle.name if stop.vehicle else "Unknown",
                    "vehicle_plate": stop.vehicle.plate if stop.vehicle else "N/A",
                    "vehicle_type": stop.vehicle.type if stop.vehicle else "MOTO",
                    "stops": [],
                    "total_distance_km": 0.0,
                    "total_time_sec": 0,
                    "estimated_cost": 0.0,
                }

            stop_data = {
                "id": stop.id,
                "vehicle_id": stop.vehicle_id,
                "route_plan_id": stop.route_plan_id,
                "sequence": stop.sequence,
                "order_id": stop.order_id,
                "order_customer_name": stop.order.customer_name if stop.order else "N/A",
                "order_address": stop.order.address_text if stop.order else "N/A",
                "order_lat": stop.order.lat if stop.order else 0,
                "order_lon": stop.order.lon if stop.order else 0,
                "planned_arrival": stop.planned_arrival,
                "planned_departure": stop.planned_departure,
                "planned_distance_from_prev_km": stop.planned_distance_from_prev_km,
                "planned_travel_time_sec": stop.planned_travel_time_sec,
                "status": stop.status,
                "frozen": stop.frozen,
            }

            vehicle_routes[stop.vehicle_id]["stops"].append(stop_data)
            vehicle_routes[stop.vehicle_id]["total_distance_km"] += stop.planned_distance_from_prev_km
            vehicle_routes[stop.vehicle_id]["total_time_sec"] += stop.planned_travel_time_sec

            # Calculate cost
            if stop.vehicle:
                vehicle_routes[stop.vehicle_id]["estimated_cost"] += (
                    stop.planned_distance_from_prev_km * stop.vehicle.cost_per_km
                )

        # Sort stops by sequence
        for v_route in vehicle_routes.values():
            v_route["stops"].sort(key=lambda x: x["sequence"])

        return {
            "route_plan_id": route_plan.id,
            "route_plan_status": route_plan.status,
            "created_at": route_plan.created_at,
            "vehicles": list(vehicle_routes.values()),
            "total_distance_km": route_plan.total_distance_km,
            "total_time_sec": route_plan.total_time_sec,
        }
