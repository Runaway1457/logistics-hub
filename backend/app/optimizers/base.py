"""
Base optimizer interface and types.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from uuid import UUID


@dataclass
class Location:
    """Represents a geographic location."""
    lat: float
    lon: float

    def to_tuple(self) -> tuple[float, float]:
        return (self.lat, self.lon)


@dataclass
class OrderInfo:
    """Order information for optimization."""
    id: UUID
    location: Location
    weight: float
    volume: float
    priority: int
    time_window_start: datetime
    time_window_end: datetime
    customer_name: str


@dataclass
class VehicleInfo:
    """Vehicle information for optimization."""
    id: UUID
    name: str
    type: str
    capacity_weight: float
    capacity_volume: float
    cost_per_km: float
    current_location: Optional[Location] = None


@dataclass
class RouteStopInfo:
    """Route stop information."""
    order_id: UUID
    vehicle_id: UUID
    sequence: int
    planned_arrival: datetime
    planned_departure: datetime
    distance_from_prev_km: float
    travel_time_sec: int
    frozen: bool = False
    location: Optional[Location] = None  # For frozen stops, carries order location
    weight: float = 0.0  # Order weight for capacity tracking
    volume: float = 0.0  # Order volume for capacity tracking


@dataclass
class VehicleRoute:
    """Complete route for a vehicle."""
    vehicle_id: UUID
    stops: list[RouteStopInfo]
    total_distance_km: float
    total_time_sec: int
    total_weight: float
    total_volume: float
    estimated_cost: float


@dataclass
class OptimizationResult:
    """Result of optimization."""
    success: bool
    routes: list[VehicleRoute] = field(default_factory=list)
    unassigned_orders: list[UUID] = field(default_factory=list)
    total_distance_km: float = 0.0
    total_time_sec: int = 0
    estimated_cost: float = 0.0
    algorithm: str = "unknown"
    error_message: Optional[str] = None


class BaseOptimizer(ABC):
    """Abstract base class for optimization algorithms."""

    @abstractmethod
    def optimize(
        self,
        orders: list[OrderInfo],
        vehicles: list[VehicleInfo],
        hub: Location,
        start_time: datetime,
        frozen_stops: Optional[list[RouteStopInfo]] = None,
    ) -> OptimizationResult:
        """
        Run optimization to assign orders to vehicles and create routes.

        Args:
            orders: List of orders to optimize
            vehicles: List of available vehicles
            hub: Hub location (start/end point)
            start_time: Route start time
            frozen_stops: Stops that cannot be modified (for reoptimization)

        Returns:
            OptimizationResult with routes and metrics
        """
        pass

    @abstractmethod
    def get_name(self) -> str:
        """Get optimizer name/algorithm identifier."""
        pass

    def validate_inputs(
        self,
        orders: list[OrderInfo],
        vehicles: list[VehicleInfo]
    ) -> Optional[str]:
        """
        Validate optimization inputs.

        Returns:
            Error message if validation fails, None otherwise
        """
        if not orders:
            return "No orders to optimize"

        if not vehicles:
            return "No vehicles available"

        # Check for invalid time windows
        for order in orders:
            if order.time_window_end <= order.time_window_start:
                return f"Invalid time window for order {order.id}"

        return None
