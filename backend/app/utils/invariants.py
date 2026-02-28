"""
Invariant checking utilities for data integrity.

These invariants ensure the system maintains consistency:
- A: No ASSIGNED orders without RouteStop in active plan
- B: DELIVERED/FAILED/IN_PROGRESS stops are frozen and never reallocated
- C: Vehicle capacity is never exceeded
"""
from dataclasses import dataclass
from typing import List, Optional
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.core.logging import get_logger
from app.models.order import Order, OrderStatus
from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus
from app.models.vehicle import Vehicle

logger = get_logger(__name__)


@dataclass
class InvariantViolation:
    """Represents an invariant violation."""
    invariant: str
    message: str
    details: dict
    severity: str  # ERROR, WARNING


@dataclass
class InvariantCheckResult:
    """Result of invariant checks."""
    passed: bool
    violations: List[InvariantViolation]
    checked_at: str
    
    def __bool__(self) -> bool:
        return self.passed


def check_invariant_a(db: Session, route_plan_id: Optional[UUID] = None) -> List[InvariantViolation]:
    """
    Invariant A: No ASSIGNED orders without RouteStop in active plan.
    
    This ensures that every order marked as ASSIGNED has a corresponding
    RouteStop in the active route plan.
    """
    violations = []
    
    # Get active plan(s) to check
    if route_plan_id:
        plans = [db.get(RoutePlan, route_plan_id)] if db.get(RoutePlan, route_plan_id) else []
    else:
        plans = db.query(RoutePlan).filter(
            RoutePlan.status == RoutePlanStatus.ACTIVE
        ).all()
    
    for plan in plans:
        # Get all order IDs in this plan's stops
        stop_order_ids = {stop.order_id for stop in plan.route_stops}
        
        # Find ASSIGNED orders
        assigned_orders = db.query(Order).filter(
            Order.status == OrderStatus.ASSIGNED
        ).all()
        
        for order in assigned_orders:
            if order.id not in stop_order_ids:
                violations.append(InvariantViolation(
                    invariant="A",
                    message=f"Order {order.id} is ASSIGNED but has no RouteStop in active plan {plan.id}",
                    details={
                        "order_id": str(order.id),
                        "route_plan_id": str(plan.id),
                        "order_status": order.status.value if hasattr(order.status, 'value') else order.status
                    },
                    severity="ERROR"
                ))
    
    return violations


def check_invariant_b(db: Session, route_plan_id: Optional[UUID] = None) -> List[InvariantViolation]:
    """
    Invariant B: DELIVERED/FAILED/IN_PROGRESS stops are frozen=True.
    
    This ensures that completed or in-progress stops cannot be reallocated.
    """
    violations = []
    
    query = db.query(RouteStop).filter(
        RouteStop.status.in_([
            RouteStopStatus.DELIVERED,
            RouteStopStatus.FAILED,
            RouteStopStatus.IN_PROGRESS
        ])
    )
    
    if route_plan_id:
        query = query.filter(RouteStop.route_plan_id == route_plan_id)
    
    stops = query.all()
    
    for stop in stops:
        if not stop.frozen:
            violations.append(InvariantViolation(
                invariant="B",
                message=f"Stop {stop.id} has status {stop.status.value if hasattr(stop.status, 'value') else stop.status} but frozen=False",
                details={
                    "stop_id": str(stop.id),
                    "order_id": str(stop.order_id),
                    "vehicle_id": str(stop.vehicle_id),
                    "status": stop.status.value if hasattr(stop.status, 'value') else stop.status,
                    "frozen": stop.frozen
                },
                severity="ERROR"
            ))
    
    return violations


def check_invariant_c(db: Session, route_plan_id: Optional[UUID] = None) -> List[InvariantViolation]:
    """
    Invariant C: Vehicle capacity (weight and volume) is never exceeded.
    
    This ensures that the sum of order weights/volumes per vehicle
    does not exceed the vehicle's capacity.
    """
    violations = []
    
    query = db.query(RoutePlan)
    if route_plan_id:
        query = query.filter(RoutePlan.id == route_plan_id)
    
    plans = query.all()
    
    for plan in plans:
        # Group stops by vehicle
        vehicle_stops = {}
        for stop in plan.route_stops:
            if stop.vehicle_id not in vehicle_stops:
                vehicle_stops[stop.vehicle_id] = []
            vehicle_stops[stop.vehicle_id].append(stop)
        
        for vehicle_id, stops in vehicle_stops.items():
            vehicle = db.get(Vehicle, vehicle_id)
            if not vehicle:
                continue
            
            # Sum up weights and volumes from orders
            total_weight = 0.0
            total_volume = 0.0
            
            for stop in stops:
                order = db.get(Order, stop.order_id)
                if order:
                    total_weight += order.weight
                    total_volume += order.volume
            
            # Check capacity
            if total_weight > vehicle.capacity_weight:
                violations.append(InvariantViolation(
                    invariant="C",
                    message=f"Vehicle {vehicle.plate} exceeds weight capacity: {total_weight:.2f} > {vehicle.capacity_weight:.2f}",
                    details={
                        "vehicle_id": str(vehicle_id),
                        "vehicle_plate": vehicle.plate,
                        "total_weight": total_weight,
                        "capacity_weight": vehicle.capacity_weight,
                        "excess": total_weight - vehicle.capacity_weight
                    },
                    severity="ERROR"
                ))
            
            if total_volume > vehicle.capacity_volume:
                violations.append(InvariantViolation(
                    invariant="C",
                    message=f"Vehicle {vehicle.plate} exceeds volume capacity: {total_volume:.4f} > {vehicle.capacity_volume:.4f}",
                    details={
                        "vehicle_id": str(vehicle_id),
                        "vehicle_plate": vehicle.plate,
                        "total_volume": total_volume,
                        "capacity_volume": vehicle.capacity_volume,
                        "excess": total_volume - vehicle.capacity_volume
                    },
                    severity="ERROR"
                ))
    
    return violations


def check_all_invariants(
    db: Session,
    route_plan_id: Optional[UUID] = None,
    raise_on_error: bool = False
) -> InvariantCheckResult:
    """
    Check all invariants and return the result.
    
    Args:
        db: Database session
        route_plan_id: Optional specific route plan to check
        raise_on_error: If True, raise exception on violations
    
    Returns:
        InvariantCheckResult with all violations
    """
    from datetime import datetime
    
    violations = []
    
    # Check each invariant
    violations.extend(check_invariant_a(db, route_plan_id))
    violations.extend(check_invariant_b(db, route_plan_id))
    violations.extend(check_invariant_c(db, route_plan_id))
    
    passed = len(violations) == 0
    
    # Log results
    if passed:
        logger.info("INVARIANTS_CHECK_PASSED", extra={"route_plan_id": str(route_plan_id) if route_plan_id else "all"})
    else:
        error_count = sum(1 for v in violations if v.severity == "ERROR")
        warning_count = sum(1 for v in violations if v.severity == "WARNING")
        logger.error(
            f"INVARIANTS_CHECK_FAILED: {error_count} errors, {warning_count} warnings",
            extra={
                "violations": [v.message for v in violations],
                "route_plan_id": str(route_plan_id) if route_plan_id else "all"
            }
        )
    
    if raise_on_error and not passed:
        from app.core.exceptions import ValidationException
        raise ValidationException(
            f"Invariant violations detected: {len(violations)} issues"
        )
    
    return InvariantCheckResult(
        passed=passed,
        violations=violations,
        checked_at=datetime.utcnow().isoformat()
    )


def verify_reoptimization_integrity(
    db: Session,
    route_plan_id: UUID,
    orders_before: set,
    orders_after: set
) -> bool:
    """
    Verify that reoptimization didn't lose any orders.
    
    Args:
        db: Database session
        route_plan_id: Route plan that was reoptimized
        orders_before: Set of order IDs before reoptimization
        orders_after: Set of order IDs after reoptimization
    
    Returns:
        True if integrity is maintained
    """
    # Check for lost orders (in before but not in after)
    lost_orders = orders_before - orders_after
    
    if lost_orders:
        logger.error(
            f"REOPTIMIZATION_INTEGRITY_ERROR: {len(lost_orders)} orders lost",
            extra={
                "route_plan_id": str(route_plan_id),
                "lost_order_ids": [str(o) for o in lost_orders]
            }
        )
        return False
    
    return True
