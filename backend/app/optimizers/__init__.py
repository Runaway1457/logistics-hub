"""
Optimizer factory and exports.
"""
from typing import Optional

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
from app.optimizers.heuristic import HeuristicOptimizer

logger = get_logger(__name__)

# Try to import OR-Tools optimizer if available
_ortools_available = False
try:
    from app.optimizers.ortools_optimizer import ORToolsOptimizer, ORTOOLS_AVAILABLE
    # Only set to True if ortools is actually installed
    _ortools_available = ORTOOLS_AVAILABLE
    if not _ortools_available:
        logger.info("OR-Tools module imported but ortools package not installed")
except ImportError:
    logger.info("OR-Tools not available, using heuristic optimizer only")


def get_optimizer(
    algorithm: Optional[str] = None,
    **kwargs
) -> BaseOptimizer:
    """
    Get an optimizer instance based on configuration.

    Args:
        algorithm: Algorithm to use ('heuristic' or 'ortools')
        **kwargs: Additional arguments for the optimizer

    Returns:
        Optimizer instance
    """
    algo = algorithm or ("ortools" if settings.enable_ortools else "heuristic")

    if algo == "ortools" and _ortools_available:
        logger.info("Using OR-Tools optimizer")
        return ORToolsOptimizer(**kwargs)
    else:
        if algo == "ortools" and not _ortools_available:
            logger.warning("OR-Tools requested but not available, falling back to heuristic")
        logger.info("Using heuristic optimizer")
        return HeuristicOptimizer(**kwargs)


def create_order_info(order) -> OrderInfo:
    """Create OrderInfo from Order model."""
    return OrderInfo(
        id=order.id,
        location=Location(lat=order.lat, lon=order.lon),
        weight=order.weight,
        volume=order.volume,
        priority=order.priority,
        time_window_start=order.time_window_start,
        time_window_end=order.time_window_end,
        customer_name=order.customer_name,
    )


def create_vehicle_info(vehicle) -> VehicleInfo:
    """Create VehicleInfo from Vehicle model."""
    current_location = None
    if vehicle.current_lat and vehicle.current_lon:
        current_location = Location(
            lat=vehicle.current_lat,
            lon=vehicle.current_lon
        )

    return VehicleInfo(
        id=vehicle.id,
        name=vehicle.name,
        type=vehicle.type,
        capacity_weight=vehicle.capacity_weight,
        capacity_volume=vehicle.capacity_volume,
        cost_per_km=vehicle.cost_per_km,
        current_location=current_location,
    )


__all__ = [
    "BaseOptimizer",
    "Location",
    "OrderInfo",
    "VehicleInfo",
    "RouteStopInfo",
    "VehicleRoute",
    "OptimizationResult",
    "HeuristicOptimizer",
    "get_optimizer",
    "create_order_info",
    "create_vehicle_info",
]
