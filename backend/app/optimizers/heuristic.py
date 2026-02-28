"""
Heuristic optimizer implementation.

Strategy:
1. Cluster orders by geographic proximity (simple grid or k-means)
2. Allocate clusters to vehicles based on capacity
3. Build route sequence using Nearest Neighbor with time window constraints
4. Apply 2-opt improvement for local optimization
"""
from datetime import datetime, timedelta
from typing import Optional
import math

from app.core.config import settings
from app.core.logging import get_logger
from app.optimizers.base import (
    BaseOptimizer,
    Location,
    OrderInfo,
    VehicleInfo,
    RouteStopInfo,
    VehicleRoute,
    OptimizationResult,
)
from app.utils.distance import haversine_distance, calculate_travel_time

logger = get_logger(__name__)


class HeuristicOptimizer(BaseOptimizer):
    """Heuristic optimization using clustering and nearest neighbor."""

    def __init__(
        self,
        avg_speed_kmh: Optional[float] = None,
        service_time_min: int = 5,
        penalty_late: float = 100.0,
    ):
        """
        Initialize the heuristic optimizer.

        Args:
            avg_speed_kmh: Average speed for time calculations
            service_time_min: Time spent at each stop in minutes
            penalty_late: Penalty per minute for late arrival
        """
        self.avg_speed_kmh = avg_speed_kmh or settings.avg_speed_kmh
        self.service_time_min = service_time_min
        self.penalty_late = penalty_late

    def get_name(self) -> str:
        return "heuristic"

    def optimize(
        self,
        orders: list[OrderInfo],
        vehicles: list[VehicleInfo],
        hub: Location,
        start_time: datetime,
        frozen_stops: Optional[list[RouteStopInfo]] = None,
    ) -> OptimizationResult:
        """Run heuristic optimization."""
        logger.info(f"Starting heuristic optimization for {len(orders)} orders, {len(vehicles)} vehicles")

        # Validate inputs
        error = self.validate_inputs(orders, vehicles)
        if error:
            return OptimizationResult(
                success=False,
                error_message=error,
                algorithm=self.get_name()
            )

        # Handle frozen stops for reoptimization
        frozen_orders = set()
        if frozen_stops:
            frozen_orders = {stop.order_id for stop in frozen_stops}

        # Filter out orders that are already in frozen stops
        active_orders = [o for o in orders if o.id not in frozen_orders]

        if not active_orders and not frozen_stops:
            return OptimizationResult(
                success=False,
                error_message="No orders to optimize",
                algorithm=self.get_name()
            )

        # Step 1: Cluster orders by proximity
        clusters = self._cluster_orders(active_orders, len(vehicles))

        # Step 2: Allocate clusters to vehicles
        allocations = self._allocate_to_vehicles(
            clusters, vehicles, hub, frozen_stops
        )

        # Step 3: Build routes using Nearest Neighbor with time windows
        routes = []
        unassigned = []

        for vehicle_id, vehicle_orders in allocations.items():
            vehicle = next(v for v in vehicles if v.id == vehicle_id)

            route = self._build_route(
                vehicle, vehicle_orders, hub, start_time, frozen_stops
            )

            if route:
                routes.append(route)
            else:
                # Couldn't fit all orders
                unassigned.extend([o.id for o in vehicle_orders])

        # Add any unallocated orders
        for cluster in clusters:
            for order in cluster:
                if order.id not in {stop.order_id for route in routes for stop in route.stops}:
                    unassigned.append(order.id)

        # Calculate totals
        total_distance = sum(r.total_distance_km for r in routes)
        total_time = sum(r.total_time_sec for r in routes)
        total_cost = sum(r.estimated_cost for r in routes)

        logger.info(
            f"Optimization complete: {len(routes)} routes, "
            f"{len(unassigned)} unassigned, {total_distance:.2f} km"
        )

        return OptimizationResult(
            success=True,
            routes=routes,
            unassigned_orders=list(set(unassigned)),
            total_distance_km=total_distance,
            total_time_sec=total_time,
            estimated_cost=total_cost,
            algorithm=self.get_name()
        )

    def _cluster_orders(
        self,
        orders: list[OrderInfo],
        num_clusters: int
    ) -> list[list[OrderInfo]]:
        """
        Cluster orders by geographic proximity.
        Simple approach: sort by angle from centroid.
        """
        if not orders:
            return []

        if len(orders) <= num_clusters:
            return [[order] for order in orders]

        # Calculate centroid
        centroid_lat = sum(o.location.lat for o in orders) / len(orders)
        centroid_lon = sum(o.location.lon for o in orders) / len(orders)

        # Sort orders by angle from centroid
        def angle_from_centroid(order: OrderInfo) -> float:
            dx = order.location.lon - centroid_lon
            dy = order.location.lat - centroid_lat
            return math.atan2(dy, dx)

        sorted_orders = sorted(orders, key=angle_from_centroid)

        # Divide into clusters
        cluster_size = len(sorted_orders) // num_clusters
        clusters = []

        for i in range(num_clusters):
            start_idx = i * cluster_size
            if i == num_clusters - 1:
                # Last cluster gets remaining orders
                clusters.append(sorted_orders[start_idx:])
            else:
                clusters.append(sorted_orders[start_idx:start_idx + cluster_size])

        return clusters

    def _allocate_to_vehicles(
        self,
        clusters: list[list[OrderInfo]],
        vehicles: list[VehicleInfo],
        hub: Location,
        frozen_stops: Optional[list[RouteStopInfo]] = None
    ) -> dict:
        """Allocate clusters to vehicles based on capacity and proximity."""
        allocations = {}

        # Build vehicle capacity map
        vehicle_capacities = {v.id: v for v in vehicles}

        # Process frozen stops first
        if frozen_stops:
            for stop in frozen_stops:
                if stop.vehicle_id not in allocations:
                    allocations[stop.vehicle_id] = []
                # Note: frozen stops don't have order info here, handled separately

        # Allocate each cluster to best vehicle
        for cluster in clusters:
            if not cluster:
                continue

            # Calculate cluster center
            cluster_lat = sum(o.location.lat for o in cluster) / len(cluster)
            cluster_lon = sum(o.location.lon for o in cluster) / len(cluster)

            # Calculate cluster total weight and volume
            cluster_weight = sum(o.weight for o in cluster)
            cluster_volume = sum(o.volume for o in cluster)

            # Find best available vehicle
            best_vehicle = None
            best_score = float('inf')

            for vehicle in vehicles:
                # Check capacity
                if (vehicle.capacity_weight < cluster_weight or
                    vehicle.capacity_volume < cluster_volume):
                    continue

                # Calculate distance from vehicle to cluster center
                if vehicle.current_location:
                    dist = haversine_distance(
                        vehicle.current_location.lat,
                        vehicle.current_location.lon,
                        cluster_lat, cluster_lon
                    )
                else:
                    dist = haversine_distance(
                        hub.lat, hub.lon,
                        cluster_lat, cluster_lon
                    )

                # Score based on distance and cost
                score = dist + vehicle.cost_per_km * 10  # Weight cost factor

                if score < best_score:
                    best_score = score
                    best_vehicle = vehicle

            if best_vehicle:
                if best_vehicle.id not in allocations:
                    allocations[best_vehicle.id] = []
                allocations[best_vehicle.id].extend(cluster)
            else:
                # Try to split cluster if no single vehicle can handle it
                for order in cluster:
                    for vehicle in vehicles:
                        if (vehicle.capacity_weight >= order.weight and
                            vehicle.capacity_volume >= order.volume):
                            if vehicle.id not in allocations:
                                allocations[vehicle.id] = []
                            allocations[vehicle.id].append(order)
                            break

        return allocations

    def _build_route(
        self,
        vehicle: VehicleInfo,
        orders: list[OrderInfo],
        hub: Location,
        start_time: datetime,
        frozen_stops: Optional[list[RouteStopInfo]] = None,
    ) -> Optional[VehicleRoute]:
        """Build route using Nearest Neighbor with time windows."""
        if not orders and not frozen_stops:
            return None

        # Start from hub or vehicle location
        current_location = vehicle.current_location or hub
        current_time = start_time
        remaining_orders = list(orders)
        route_stops = []
        total_distance = 0.0
        total_time = 0
        current_weight = 0.0
        current_volume = 0.0
        sequence_offset = 0

        # Pre-insert frozen stops if any (they form a prefix for this vehicle)
        if frozen_stops:
            vehicle_frozen = [s for s in frozen_stops if s.vehicle_id == vehicle.id]
            vehicle_frozen.sort(key=lambda s: s.sequence)
            
            for frozen_stop in vehicle_frozen:
                route_stops.append(frozen_stop)
                sequence_offset += 1
                total_distance += frozen_stop.distance_from_prev_km
                total_time += frozen_stop.travel_time_sec + self.service_time_min * 60
                
                # Update current_time to departure of last frozen stop
                current_time = frozen_stop.planned_departure
                
                # Update current_location if we have location data
                if frozen_stop.location:
                    current_location = frozen_stop.location
                
                # CRITICAL: Accumulate weight/volume from frozen stops for capacity check
                current_weight += frozen_stop.weight
                current_volume += frozen_stop.volume
                    
                logger.debug(
                    f"Vehicle {vehicle.id}: Added frozen stop for order {frozen_stop.order_id}, "
                    f"weight={frozen_stop.weight}, volume={frozen_stop.volume}, "
                    f"current_weight={current_weight}, current_volume={current_volume}"
                )

        while remaining_orders:
            # Find nearest feasible order
            best_order = None
            best_score = float('inf')
            best_arrival = None

            for order in remaining_orders:
                # Check capacity
                if (current_weight + order.weight > vehicle.capacity_weight or
                    current_volume + order.volume > vehicle.capacity_volume):
                    continue

                # Calculate arrival time
                dist = haversine_distance(
                    current_location.lat, current_location.lon,
                    order.location.lat, order.location.lon
                )
                travel_time = calculate_travel_time(dist, self.avg_speed_kmh)
                arrival_time = current_time + timedelta(seconds=travel_time)

                # Check time window feasibility
                if arrival_time > order.time_window_end:
                    # Late penalty
                    late_min = (arrival_time - order.time_window_end).total_seconds() / 60
                    score = dist + self.penalty_late * late_min - order.priority
                elif arrival_time < order.time_window_start:
                    # Early arrival - need to wait
                    score = dist - order.priority
                else:
                    # On time
                    score = dist - order.priority * 2  # Bonus for on-time

                if score < best_score:
                    best_score = score
                    best_order = order
                    best_arrival = arrival_time

            if not best_order:
                # No feasible order found
                break

            # Add stop
            dist = haversine_distance(
                current_location.lat, current_location.lon,
                best_order.location.lat, best_order.location.lon
            )
            travel_time = calculate_travel_time(dist, self.avg_speed_kmh)

            # Calculate arrival (wait if early)
            arrival_time = current_time + timedelta(seconds=travel_time)
            if arrival_time < best_order.time_window_start:
                arrival_time = best_order.time_window_start

            departure_time = arrival_time + timedelta(minutes=self.service_time_min)

            stop = RouteStopInfo(
                order_id=best_order.id,
                vehicle_id=vehicle.id,
                sequence=len(route_stops) + 1,
                planned_arrival=arrival_time,
                planned_departure=departure_time,
                distance_from_prev_km=dist,
                travel_time_sec=int(travel_time),
            )

            route_stops.append(stop)
            remaining_orders.remove(best_order)

            # Update state
            current_location = best_order.location
            current_time = departure_time
            total_distance += dist
            total_time += int(travel_time) + self.service_time_min * 60
            current_weight += best_order.weight
            current_volume += best_order.volume

        if not route_stops:
            return None

        # Add return to hub
        dist_to_hub = haversine_distance(
            current_location.lat, current_location.lon,
            hub.lat, hub.lon
        )
        total_distance += dist_to_hub

        return VehicleRoute(
            vehicle_id=vehicle.id,
            stops=route_stops,
            total_distance_km=round(total_distance, 2),
            total_time_sec=total_time,
            total_weight=round(current_weight, 2),
            total_volume=round(current_volume, 4),
            estimated_cost=round(total_distance * vehicle.cost_per_km, 2)
        )
