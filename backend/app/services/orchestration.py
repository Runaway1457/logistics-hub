"""
Orchestration service for automated optimization scheduling.

This service manages:
- Periodic reoptimization checks
- Event-triggered optimization
- Threshold-based decisions
"""
import time
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import and_, func

from app.core.config import settings
from app.core.logging import get_logger
from app.models.order import Order, OrderStatus
from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus
from app.models.vehicle import Vehicle, VehicleStatus
from app.services.optimization import OptimizationService
from app.utils.invariants import check_all_invariants

logger = get_logger(__name__)


class OrchestrationService:
    """Service for automated orchestration of optimization."""

    def __init__(self, db: Session):
        self.db = db
        self.optimization_service = OptimizationService(db)

    def evaluate_reoptimize_need(self) -> dict:
        """
        Evaluate if reoptimization is needed.
        
        Returns dict with:
        - needed: bool
        - reason: str
        - new_orders_count: int
        - editable_stops_count: int
        - estimated_gain_pct: float
        """
        active_plan = self.db.query(RoutePlan).filter(
            RoutePlan.status == RoutePlanStatus.ACTIVE
        ).first()

        if not active_plan:
            return {
                "needed": True,
                "reason": "no_active_plan",
                "new_orders_count": 0,
                "editable_stops_count": 0,
                "estimated_gain_pct": 0.0
            }

        # Count new pending orders
        new_orders_count = self.db.query(Order).filter(
            Order.status == OrderStatus.PENDING
        ).count()

        # Count editable stops (non-frozen PENDING)
        editable_stops_count = self.db.query(RouteStop).filter(
            and_(
                RouteStop.route_plan_id == active_plan.id,
                RouteStop.frozen == False,
                RouteStop.status == RouteStopStatus.PENDING
            )
        ).count()

        # Check if we have urgent orders (short time windows)
        now = datetime.utcnow()
        urgent_orders = self.db.query(Order).filter(
            and_(
                Order.status == OrderStatus.PENDING,
                Order.time_window_end <= now + timedelta(hours=1)
            )
        ).count()

        # Calculate estimated gain
        # Simple heuristic: more new orders relative to editable = higher gain potential
        if editable_stops_count > 0:
            ratio = new_orders_count / editable_stops_count
            estimated_gain_pct = min(ratio * 20, 50)  # Cap at 50%
        else:
            estimated_gain_pct = 30.0 if new_orders_count > 0 else 0.0

        # Decision logic
        needed = False
        reason = "not_needed"

        if new_orders_count > 0 and editable_stops_count == 0:
            needed = True
            reason = "new_orders_no_editable"
        elif new_orders_count > 0 and ratio > settings.reoptimize_threshold:
            needed = True
            reason = "threshold_exceeded"
        elif urgent_orders > 0:
            needed = True
            reason = "urgent_orders"
        elif estimated_gain_pct >= settings.reopt_min_gain_pct:
            needed = True
            reason = "gain_threshold"

        return {
            "needed": needed,
            "reason": reason,
            "new_orders_count": new_orders_count,
            "editable_stops_count": editable_stops_count,
            "urgent_orders_count": urgent_orders,
            "estimated_gain_pct": round(estimated_gain_pct, 2)
        }

    def run_scheduled_optimization(self) -> Optional[dict]:
        """
        Run scheduled optimization if needed.
        
        Returns optimization result or None if not needed.
        """
        logger.info("ORCHESTRATION_TICK: Checking reoptimization need")
        
        evaluation = self.evaluate_reoptimize_need()
        
        logger.info(
            f"ORCHESTRATION_EVAL: needed={evaluation['needed']}, "
            f"reason={evaluation['reason']}, "
            f"new_orders={evaluation['new_orders_count']}, "
            f"editable_stops={evaluation['editable_stops_count']}"
        )

        if not evaluation["needed"]:
            return None

        return self.execute_reoptimization(evaluation["reason"])

    def execute_reoptimization(self, reason: str) -> dict:
        """
        Execute reoptimization.
        
        Args:
            reason: Reason for reoptimization
            
        Returns:
            Result dict with optimization details
        """
        start_time = time.time()
        
        logger.info(f"REOPTIMIZE_TRIGGERED: reason={reason}")
        
        try:
            result = self.optimization_service.run_optimization(
                algorithm="heuristic",
                reoptimize=True
            )
            
            elapsed = time.time() - start_time
            
            # Check invariants after optimization
            invariant_result = check_all_invariants(
                self.db, 
                route_plan_id=result.route_plan_id
            )
            
            logger.info(
                f"REOPTIMIZE_COMPLETE: "
                f"route_plan_id={result.route_plan_id}, "
                f"stops={result.total_stops}, "
                f"vehicles={result.total_vehicles_used}, "
                f"distance_km={result.total_distance_km:.2f}, "
                f"unassigned={len(result.unassigned_orders)}, "
                f"elapsed_sec={elapsed:.2f}, "
                f"invariants_ok={invariant_result.passed}"
            )
            
            return {
                "success": True,
                "route_plan_id": str(result.route_plan_id),
                "total_stops": result.total_stops,
                "total_vehicles": result.total_vehicles_used,
                "total_distance_km": result.total_distance_km,
                "unassigned_count": len(result.unassigned_orders),
                "elapsed_sec": round(elapsed, 2),
                "reason": reason,
                "invariants_ok": invariant_result.passed
            }
            
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(
                f"REOPTIMIZE_FAILED: reason={reason}, error={str(e)}, elapsed_sec={elapsed:.2f}"
            )
            return {
                "success": False,
                "error": str(e),
                "elapsed_sec": round(elapsed, 2),
                "reason": reason
            }

    def maybe_trigger_reoptimize_async(self, background_tasks) -> bool:
        """
        Maybe trigger async reoptimization based on new order.
        
        Used when orchestration is disabled but we want to check
        for urgent cases.
        
        Args:
            background_tasks: FastAPI BackgroundTasks
            
        Returns:
            True if reoptimization was triggered
        """
        if settings.orchestration_enabled:
            # Orchestration is enabled, scheduler will handle it
            return False
        
        evaluation = self.evaluate_reoptimize_need()
        
        # Only trigger for urgent cases when orchestration is off
        if evaluation["needed"] and evaluation["reason"] == "urgent_orders":
            logger.info("ASYNC_REOPTIMIZE_TRIGGERED: urgent_orders detected")
            background_tasks.add_task(self.execute_reoptimization, "async_urgent")
            return True
        
        return False

    def calculate_estimated_cost(self, route_plan_id: UUID) -> dict:
        """
        Calculate estimated cost for a route plan.
        
        Returns cost breakdown including distance, time, and penalties.
        """
        route_plan = self.db.get(RoutePlan, route_plan_id)
        if not route_plan:
            return {}
        
        total_distance_km = 0.0
        total_penalty = 0.0
        vehicle_costs = {}
        
        for stop in route_plan.route_stops:
            total_distance_km += stop.planned_distance_from_prev_km
            
            # Calculate potential late penalty
            order = self.db.get(Order, stop.order_id)
            if order:
                # Estimate if we'll be late
                if stop.planned_arrival > order.time_window_end:
                    late_minutes = (stop.planned_arrival - order.time_window_end).total_seconds() / 60
                    total_penalty += late_minutes * settings.late_penalty_per_min
            
            # Track per vehicle
            if stop.vehicle_id not in vehicle_costs:
                vehicle = self.db.get(Vehicle, stop.vehicle_id)
                vehicle_costs[str(stop.vehicle_id)] = {
                    "distance_km": 0.0,
                    "cost_per_km": vehicle.cost_per_km if vehicle else 0.5,
                    "stops": 0
                }
            
            vehicle_costs[str(stop.vehicle_id)]["distance_km"] += stop.planned_distance_from_prev_km
            vehicle_costs[str(stop.vehicle_id)]["stops"] += 1
        
        # Calculate per-vehicle costs
        total_transport_cost = 0.0
        for vid, data in vehicle_costs.items():
            data["transport_cost"] = data["distance_km"] * data["cost_per_km"]
            total_transport_cost += data["transport_cost"]
        
        return {
            "total_distance_km": round(total_distance_km, 2),
            "transport_cost": round(total_transport_cost, 2),
            "late_penalty": round(total_penalty, 2),
            "total_estimated_cost": round(total_transport_cost + total_penalty, 2),
            "vehicle_costs": vehicle_costs
        }
