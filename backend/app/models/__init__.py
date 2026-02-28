"""
Models package - all SQLAlchemy models.
"""
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleType, VehicleStatus
from app.models.order import Order, OrderStatus, FailureReason, SourceChannel
from app.models.route import (
    RoutePlan,
    RoutePlanStatus,
    RouteStop,
    RouteStopStatus,
    ExecutionEvent,
    GPSPing
)
from app.models.assignment import VehicleAssignment
from app.models.routing import DistanceCache

__all__ = [
    # User
    "User",
    # Vehicle
    "Vehicle",
    "VehicleType",
    "VehicleStatus",
    # Order
    "Order",
    "OrderStatus",
    "FailureReason",
    "SourceChannel",
    # Route
    "RoutePlan",
    "RoutePlanStatus",
    "RouteStop",
    "RouteStopStatus",
    "ExecutionEvent",
    "GPSPing",
    # Assignment
    "VehicleAssignment",
    # Routing
    "DistanceCache",
]
