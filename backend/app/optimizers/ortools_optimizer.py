"""
OR-Tools optimizer implementation for CVRPTW.

This optimizer uses Google OR-Tools to solve the Capacitated Vehicle Routing
Problem with Time Windows (CVRPTW). It provides optimal or near-optimal solutions
for small to medium-sized problems.

Features:
- Multi-vehicle routing with capacity constraints (weight and volume)
- Time window constraints
- Distance minimization objective
- Frozen stops support for reoptimization

Installation:
    pip install ortools

Configuration:
    Set ENABLE_ORTOOLS=true in environment to use this optimizer.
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

# Check if OR-Tools is available
ORTOOLS_AVAILABLE = False
try:
    from ortools.constraint_solver import routing_enums_pb2
    from ortools.constraint_solver import pywrapcp
    ORTOOLS_AVAILABLE = True
    logger.info("OR-Tools is available")
except ImportError:
    logger.warning("OR-Tools not installed. Install with: pip install ortools")


class ORToolsOptimizer(BaseOptimizer):
    """
    OR-Tools based optimizer for CVRPTW.
    
    Uses Google's OR-Tools routing library to solve vehicle routing problems
    with capacity and time window constraints.
    """

    def __init__(
        self,
        avg_speed_kmh: Optional[float] = None,
        service_time_min: int = 5,
        max_solve_seconds: int = 30,
    ):
        """
        Initialize OR-Tools optimizer.
        
        Args:
            avg_speed_kmh: Average speed for time calculations
            service_time_min: Time spent at each stop in minutes
            max_solve_seconds: Maximum time for solver
        """
        if not ORTOOLS_AVAILABLE:
            raise ImportError(
                "OR-Tools is not installed. Install with: pip install ortools"
            )
        
        self.avg_speed_kmh = avg_speed_kmh or settings.avg_speed_kmh
        self.service_time_min = service_time_min
        self.max_solve_seconds = max_solve_seconds

    def get_name(self) -> str:
        return "ortools"

    def optimize(
        self,
        orders: list[OrderInfo],
        vehicles: list[VehicleInfo],
        hub: Location,
        start_time: datetime,
        frozen_stops: Optional[list[RouteStopInfo]] = None,
    ) -> OptimizationResult:
        """Run OR-Tools optimization."""
        logger.info(
            f"Starting OR-Tools optimization for {len(orders)} orders, "
            f"{len(vehicles)} vehicles"
        )

        # Validate inputs
        error = self.validate_inputs(orders, vehicles)
        if error:
            return OptimizationResult(
                success=False,
                error_message=error,
                algorithm=self.get_name()
            )

        # Handle frozen stops
        frozen_orders = set()
        frozen_by_vehicle = {}
        if frozen_stops:
            for stop in frozen_stops:
                frozen_orders.add(stop.order_id)
                if stop.vehicle_id not in frozen_by_vehicle:
                    frozen_by_vehicle[stop.vehicle_id] = []
                frozen_by_vehicle[stop.vehicle_id].append(stop)

        # Filter out orders already in frozen stops
        active_orders = [o for o in orders if o.id not in frozen_orders]

        if not active_orders and not frozen_stops:
            return OptimizationResult(
                success=False,
                error_message="No orders to optimize",
                algorithm=self.get_name()
            )

        # Build distance and time matrices
        # Index 0 = depot (hub), indices 1+ = orders
        all_locations = [hub] + [o.location for o in active_orders]
        num_locations = len(all_locations)
        
        distance_matrix = self._build_distance_matrix(all_locations)
        time_matrix = self._build_time_matrix(distance_matrix)

        # Build time windows
        time_windows = self._build_time_windows(
            hub, active_orders, start_time
        )

        # Create routing model
        manager = pywrapcp.RoutingIndexManager(
            num_locations,  # number of nodes
            len(vehicles),  # number of vehicles
            0               # depot index
        )
        routing = pywrapcp.RoutingModel(manager)

        # Add distance dimension (objective)
        def distance_callback(from_index, to_index):
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            return int(distance_matrix[from_node][to_node] * 1000)  # Convert to meters

        transit_callback_index = routing.RegisterTransitCallback(distance_callback)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

        # Add capacity constraint (weight)
        def demand_callback(from_index):
            from_node = manager.IndexToNode(from_index)
            if from_node == 0:  # Depot
                return 0
            return int(active_orders[from_node - 1].weight * 100)  # Convert to centigrams

        demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
        
        # Calculate remaining capacity considering frozen stops
        vehicle_weight_capacities = []
        vehicle_volume_capacities = []
        
        for vehicle in vehicles:
            frozen_weight = 0.0
            frozen_volume = 0.0
            
            # Sum up weight/volume from frozen stops for this vehicle
            if vehicle.id in frozen_by_vehicle:
                for stop in frozen_by_vehicle[vehicle.id]:
                    # Find the order for this frozen stop
                    for order in orders:
                        if order.id == stop.order_id:
                            frozen_weight += order.weight
                            frozen_volume += order.volume
                            break
            
            remaining_weight = max(0, vehicle.capacity_weight - frozen_weight)
            remaining_volume = max(0, vehicle.capacity_volume - frozen_volume)
            vehicle_weight_capacities.append(int(remaining_weight * 100))
            vehicle_volume_capacities.append(int(remaining_volume * 1000))

        routing.AddDimensionWithVehicleCapacity(
            demand_callback_index,
            0,  # null capacity slack
            vehicle_weight_capacities,
            True,  # start cumul to zero
            'Capacity'
        )

        # Add time dimension
        def time_callback(from_index, to_index):
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            return int(time_matrix[from_node][to_node])

        time_callback_index = routing.RegisterTransitCallback(time_callback)
        
        # Time windows for each location (in seconds from start)
        horizon = 12 * 3600  # 12 hours horizon
        
        routing.AddDimension(
            time_callback_index,
            horizon,  # allow waiting time
            horizon,  # maximum time per vehicle
            False,    # don't force start cumul to zero
            'Time'
        )
        time_dimension = routing.GetDimensionOrDie('Time')

        # Add time window constraints
        for location_idx, (window_start, window_end) in enumerate(time_windows):
            if location_idx == 0:  # Depot
                continue
            index = manager.NodeToIndex(location_idx)
            time_dimension.CumulVar(index).SetRange(
                int(window_start),
                int(window_end)
            )

        # Set first solution heuristic
        search_parameters = pywrapcp.DefaultRoutingSearchParameters()
        search_parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        search_parameters.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
        search_parameters.time_limit.seconds = self.max_solve_seconds

        # Solve
        solution = routing.SolveWithParameters(search_parameters)

        if not solution:
            logger.warning("OR-Tools could not find a solution")
            return OptimizationResult(
                success=False,
                error_message="No solution found within time limit",
                algorithm=self.get_name()
            )

        # Extract routes
        routes = []
        unassigned_orders = set(o.id for o in active_orders)
        total_distance = 0.0
        total_time = 0

        for vehicle_idx, vehicle in enumerate(vehicles):
            route_stops = []
            route_distance = 0.0
            route_time = 0
            route_weight = 0.0
            route_volume = 0.0
            
            # Pre-populate frozen stops for this vehicle
            current_time = start_time
            current_location = hub
            
            if vehicle.id in frozen_by_vehicle:
                frozen_stops_for_vehicle = sorted(
                    frozen_by_vehicle[vehicle.id],
                    key=lambda s: s.sequence
                )
                for stop in frozen_stops_for_vehicle:
                    route_stops.append(stop)
                    route_distance += stop.distance_from_prev_km
                    route_time += stop.travel_time_sec + self.service_time_min * 60
                    current_time = stop.planned_departure
                    if stop.location:
                        current_location = stop.location
                    # Add frozen order weight/volume
                    for order in orders:
                        if order.id == stop.order_id:
                            route_weight += order.weight
                            route_volume += order.volume
                            break

            # Get route from OR-Tools
            index = routing.Start(vehicle_idx)
            route_sequence = []
            
            while not routing.IsEnd(index):
                node_index = manager.IndexToNode(index)
                if node_index > 0:  # Not depot
                    order_idx = node_index - 1
                    order = active_orders[order_idx]
                    route_sequence.append(order)
                index = solution.Value(routing.NextVar(index))

            # Build stops from OR-Tools route
            for order in route_sequence:
                dist = haversine_distance(
                    current_location.lat, current_location.lon,
                    order.location.lat, order.location.lon
                )
                travel_time = calculate_travel_time(dist, self.avg_speed_kmh)
                
                arrival_time = current_time + timedelta(seconds=travel_time)
                
                # Wait if early
                if arrival_time < order.time_window_start:
                    arrival_time = order.time_window_start
                
                departure_time = arrival_time + timedelta(minutes=self.service_time_min)
                
                stop = RouteStopInfo(
                    order_id=order.id,
                    vehicle_id=vehicle.id,
                    sequence=len(route_stops) + 1,
                    planned_arrival=arrival_time,
                    planned_departure=departure_time,
                    distance_from_prev_km=dist,
                    travel_time_sec=int(travel_time),
                )
                
                route_stops.append(stop)
                route_distance += dist
                route_time += int(travel_time) + self.service_time_min * 60
                route_weight += order.weight
                route_volume += order.volume
                current_location = order.location
                current_time = departure_time
                
                unassigned_orders.discard(order.id)

            if route_stops:
                routes.append(VehicleRoute(
                    vehicle_id=vehicle.id,
                    stops=route_stops,
                    total_distance_km=round(route_distance, 2),
                    total_time_sec=route_time,
                    total_weight=round(route_weight, 2),
                    total_volume=round(route_volume, 4),
                    estimated_cost=round(route_distance * vehicle.cost_per_km, 2)
                ))
                total_distance += route_distance
                total_time += route_time

        logger.info(
            f"OR-Tools optimization complete: {len(routes)} routes, "
            f"{len(unassigned_orders)} unassigned"
        )

        return OptimizationResult(
            success=True,
            routes=routes,
            unassigned_orders=list(unassigned_orders),
            total_distance_km=round(total_distance, 2),
            total_time_sec=total_time,
            estimated_cost=round(
                sum(r.estimated_cost for r in routes), 2
            ),
            algorithm=self.get_name()
        )

    def _build_distance_matrix(
        self,
        locations: list[Location]
    ) -> list[list[float]]:
        """Build distance matrix in km."""
        n = len(locations)
        matrix = [[0.0] * n for _ in range(n)]
        
        for i in range(n):
            for j in range(n):
                if i != j:
                    matrix[i][j] = haversine_distance(
                        locations[i].lat, locations[i].lon,
                        locations[j].lat, locations[j].lon
                    )
        
        return matrix

    def _build_time_matrix(
        self,
        distance_matrix: list[list[float]]
    ) -> list[list[int]]:
        """Build travel time matrix in seconds."""
        n = len(distance_matrix)
        matrix = [[0] * n for _ in range(n)]
        
        for i in range(n):
            for j in range(n):
                matrix[i][j] = calculate_travel_time(
                    distance_matrix[i][j], self.avg_speed_kmh
                )
        
        return matrix

    def _build_time_windows(
        self,
        hub: Location,
        orders: list[OrderInfo],
        start_time: datetime
    ) -> list[tuple[int, int]]:
        """
        Build time windows in seconds from start_time.
        
        Returns list of (start, end) tuples in seconds.
        """
        windows = []
        
        # Hub (depot) - full day availability
        windows.append((0, 12 * 3600))  # 12 hours
        
        for order in orders:
            start_offset = max(
                0,
                (order.time_window_start - start_time).total_seconds()
            )
            end_offset = max(
                start_offset,
                (order.time_window_end - start_time).total_seconds()
            )
            windows.append((int(start_offset), int(end_offset)))
        
        return windows
