"""
KPI service for metrics calculation.
"""
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID
from collections import defaultdict

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from app.models.order import Order, OrderStatus
from app.models.route import GPSPing, RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus
from app.models.vehicle import Vehicle, VehicleStatus
from app.core.config import settings


class KPIService:
    """Service for KPI calculations."""

    def __init__(self, db: Session):
        self.db = db

    def calculate_kpis(
        self,
        start_date: datetime,
        end_date: datetime,
        route_plan_id: Optional[UUID] = None,
    ) -> dict:
        """Calculate KPIs for a date range."""
        # Base query for route plans
        plan_query = self.db.query(RoutePlan).filter(
            and_(
                RoutePlan.created_at >= start_date,
                RoutePlan.created_at <= end_date
            )
        )

        if route_plan_id:
            plan_query = plan_query.filter(RoutePlan.id == route_plan_id)

        route_plans = plan_query.all()

        if not route_plans:
            return self._empty_kpi_response(start_date, end_date)

        plan_ids = [rp.id for rp in route_plans]

        # Get all stops
        stops = self.db.query(RouteStop).filter(
            RouteStop.route_plan_id.in_(plan_ids)
        ).all()

        # Get orders for these stops
        order_ids = [s.order_id for s in stops]
        orders = self.db.query(Order).filter(Order.id.in_(order_ids)).all()
        order_map = {o.id: o for o in orders}

        # Distance metrics
        total_km_planned = sum(
            stop.planned_distance_from_prev_km for stop in stops
        )

        # Calculate executed distance from GPS pings
        vehicle_ids = list(set(stop.vehicle_id for stop in stops))
        total_km_executed = self._calculate_executed_distance(
            vehicle_ids, start_date, end_date
        )

        # Delivery metrics - measure against customer time window, not planned arrival
        # On-time = actual_arrival <= order.time_window_end (SLA compliance)
        total_deliveries = len(stops)
        deliveries_on_time = 0
        deliveries_late = 0
        total_late_minutes = 0
        
        for s in stops:
            if s.status == RouteStopStatus.DELIVERED and s.actual_arrival:
                order = order_map.get(s.order_id)
                if order and order.time_window_end:
                    if s.actual_arrival <= order.time_window_end:
                        deliveries_on_time += 1
                    else:
                        deliveries_late += 1
                        late_min = (s.actual_arrival - order.time_window_end).total_seconds() / 60
                        total_late_minutes += late_min
                else:
                    # Fallback to planned_arrival if no time_window_end
                    if s.actual_arrival <= s.planned_arrival:
                        deliveries_on_time += 1
                    else:
                        deliveries_late += 1
                        
        deliveries_failed = len([
            s for s in stops if s.status == RouteStopStatus.FAILED
        ])
        
        # Failures by reason
        failures_by_reason = defaultdict(int)
        for s in stops:
            if s.status == RouteStopStatus.FAILED:
                order = order_map.get(s.order_id)
                if order and order.failure_reason:
                    failures_by_reason[order.failure_reason] += 1
                else:
                    failures_by_reason["UNKNOWN"] += 1

        # Time metrics
        avg_delivery_time = self._calculate_avg_delivery_time(stops)

        # Capacity metrics
        total_weight = sum(
            order_map.get(s.order_id, Order(weight=0)).weight
            for s in stops if s.status == RouteStopStatus.DELIVERED
        )
        total_volume = sum(
            order_map.get(s.order_id, Order(volume=0)).volume
            for s in stops if s.status == RouteStopStatus.DELIVERED
        )

        # Capacity utilization
        capacity_utilization = self._calculate_capacity_utilization(stops, order_map)
        
        # Weight utilization
        weight_utilization = self._calculate_weight_utilization(stops, order_map)
        volume_utilization = self._calculate_volume_utilization(stops, order_map)

        # Cost metrics
        vehicles = self.db.query(Vehicle).filter(
            Vehicle.id.in_(vehicle_ids)
        ).all()
        vehicle_map = {v.id: v for v in vehicles}

        estimated_cost = sum(
            stop.planned_distance_from_prev_km * vehicle_map.get(stop.vehicle_id, Vehicle(cost_per_km=0.5)).cost_per_km
            for stop in stops
        )
        
        # Calculate late penalty cost
        late_penalty_cost = total_late_minutes * settings.late_penalty_per_min
        total_estimated_cost = estimated_cost + late_penalty_cost

        # Calculate variance
        km_variance = total_km_executed - total_km_planned
        km_variance_percent = (km_variance / total_km_planned * 100) if total_km_planned > 0 else 0

        # Calculate productivity (deliveries per vehicle per hour)
        total_time_hours = sum(
            s.planned_travel_time_sec for s in stops
        ) / 3600 if stops else 0
        productivity = (deliveries_on_time + deliveries_late) / max(total_time_hours, 1) if total_time_hours > 0 else 0

        return {
            "period_start": start_date,
            "period_end": end_date,
            "total_km_planned": round(total_km_planned, 2),
            "total_km_executed": round(total_km_executed, 2),
            "km_variance_percent": round(km_variance_percent, 2),
            "avg_delivery_time_min": round(avg_delivery_time, 2),
            "avg_travel_time_min": round(
                sum(s.planned_travel_time_sec for s in stops) / max(len(stops), 1) / 60, 2
            ),
            "total_deliveries": total_deliveries,
            "deliveries_on_time": deliveries_on_time,
            "deliveries_late": deliveries_late,
            "avg_late_minutes": round(total_late_minutes / max(deliveries_late, 1), 2) if deliveries_late > 0 else 0,
            "deliveries_failed": deliveries_failed,
            "failures_by_reason": dict(failures_by_reason),
            "on_time_rate": round(
                deliveries_on_time / max(deliveries_on_time + deliveries_late, 1) * 100, 2
            ),
            "failure_rate": round(
                deliveries_failed / max(total_deliveries, 1) * 100, 2
            ),
            "total_weight_delivered": round(total_weight, 2),
            "total_volume_delivered": round(total_volume, 4),
            "avg_capacity_utilization": round(capacity_utilization, 2),
            "avg_weight_utilization": round(weight_utilization, 2),
            "avg_volume_utilization": round(volume_utilization, 2),
            "estimated_cost": round(estimated_cost, 2),
            "late_penalty_cost": round(late_penalty_cost, 2),
            "total_estimated_cost": round(total_estimated_cost, 2),
            "actual_cost": round(estimated_cost * (1 + km_variance_percent / 100), 2),
            "cost_variance_percent": round(km_variance_percent, 2),
            "vehicles_used": len(vehicle_ids),
            "avg_stops_per_vehicle": round(len(stops) / max(len(vehicle_ids), 1), 2),
            "productivity_deliveries_per_hour": round(productivity, 2),
        }

    def get_dashboard_stats(self) -> dict:
        """Get real-time dashboard statistics."""
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

        # Order counts
        order_counts = dict(
            self.db.query(Order.status, func.count(Order.id))
            .group_by(Order.status)
            .all()
        )

        # Vehicle counts
        vehicle_counts = dict(
            self.db.query(Vehicle.status, func.count(Vehicle.id))
            .group_by(Vehicle.status)
            .all()
        )

        # Today's deliveries
        today_deliveries = self.db.query(RouteStop).join(RoutePlan).filter(
            and_(
                RoutePlan.created_at >= today,
                RouteStop.status == RouteStopStatus.DELIVERED
            )
        ).count()

        # Active route plan
        active_plan = self.db.query(RoutePlan).filter(
            RoutePlan.status == RoutePlanStatus.ACTIVE
        ).first()

        # Today's KPIs
        today_kpis = self.calculate_kpis(today, datetime.utcnow())

        return {
            "pending_orders": order_counts.get(OrderStatus.PENDING, 0),
            "in_progress_orders": order_counts.get(OrderStatus.IN_PROGRESS, 0),
            "completed_orders": order_counts.get(OrderStatus.DELIVERED, 0),
            "failed_orders": order_counts.get(OrderStatus.FAILED, 0),
            "today_deliveries": today_deliveries,
            "today_on_time_rate": today_kpis["on_time_rate"],
            "today_km_executed": today_kpis["total_km_executed"],
            "today_estimated_cost": today_kpis["estimated_cost"],
            "vehicles_available": vehicle_counts.get(VehicleStatus.AVAILABLE, 0),
            "vehicles_on_route": vehicle_counts.get(VehicleStatus.ON_ROUTE, 0),
            "vehicles_maintenance": vehicle_counts.get(VehicleStatus.MAINTENANCE, 0),
            "active_route_plan_id": str(active_plan.id) if active_plan else None,
            "active_route_plan_status": active_plan.status if active_plan else None,
        }

    def get_vehicle_kpis(
        self,
        vehicle_id: UUID,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> dict:
        """Get KPIs for a specific vehicle."""
        vehicle = self.db.get(Vehicle, vehicle_id)
        if not vehicle:
            return {}

        if not start_date:
            start_date = datetime.utcnow() - timedelta(days=7)
        if not end_date:
            end_date = datetime.utcnow()

        # Get stops for this vehicle
        stops = self.db.query(RouteStop).join(RoutePlan).filter(
            and_(
                RouteStop.vehicle_id == vehicle_id,
                RoutePlan.created_at >= start_date,
                RoutePlan.created_at <= end_date
            )
        ).all()

        if not stops:
            return {
                "vehicle_id": str(vehicle_id),
                "vehicle_name": vehicle.name,
                "vehicle_plate": vehicle.plate,
                "vehicle_type": vehicle.type,
                "total_deliveries": 0,
                "total_km": 0,
                "total_time_sec": 0,
                "on_time_rate": 0,
                "failure_rate": 0,
                "estimated_cost": 0,
                "capacity_utilization": 0,
            }

        total_deliveries = len(stops)
        delivered = [s for s in stops if s.status == RouteStopStatus.DELIVERED]
        failed = [s for s in stops if s.status == RouteStopStatus.FAILED]

        # Get orders for capacity and time window calculation
        order_ids = [s.order_id for s in stops]
        orders = self.db.query(Order).filter(Order.id.in_(order_ids)).all()
        order_map = {o.id: o for o in orders}

        # On-time = actual_arrival <= order.time_window_end (SLA compliance)
        on_time = []
        for s in delivered:
            if s.actual_arrival:
                order = order_map.get(s.order_id)
                if order and order.time_window_end:
                    if s.actual_arrival <= order.time_window_end:
                        on_time.append(s)
                else:
                    # Fallback to planned_arrival if no time_window_end
                    if s.actual_arrival <= s.planned_arrival:
                        on_time.append(s)

        total_weight = sum(order_map.get(s.order_id, Order(weight=0)).weight for s in stops)
        capacity_utilization = (total_weight / vehicle.capacity_weight * 100) if vehicle.capacity_weight > 0 else 0

        total_km = sum(s.planned_distance_from_prev_km for s in stops)
        total_time = sum(s.planned_travel_time_sec for s in stops)

        return {
            "vehicle_id": str(vehicle_id),
            "vehicle_name": vehicle.name,
            "vehicle_plate": vehicle.plate,
            "vehicle_type": vehicle.type,
            "total_deliveries": total_deliveries,
            "total_km": round(total_km, 2),
            "total_time_sec": total_time,
            "on_time_rate": round(len(on_time) / max(len(delivered), 1) * 100, 2),
            "failure_rate": round(len(failed) / max(total_deliveries, 1) * 100, 2),
            "estimated_cost": round(total_km * vehicle.cost_per_km, 2),
            "capacity_utilization": round(capacity_utilization, 2),
        }

    def _calculate_executed_distance(
        self,
        vehicle_ids: list[UUID],
        start_date: datetime,
        end_date: datetime
    ) -> float:
        """Calculate executed distance from GPS pings."""
        from app.utils.distance import haversine_distance

        total_distance = 0.0

        for vehicle_id in vehicle_ids:
            pings = self.db.query(GPSPing).filter(
                and_(
                    GPSPing.vehicle_id == vehicle_id,
                    GPSPing.ts >= start_date,
                    GPSPing.ts <= end_date
                )
            ).order_by(GPSPing.ts).all()

            for i in range(1, len(pings)):
                total_distance += haversine_distance(
                    pings[i-1].lat, pings[i-1].lon,
                    pings[i].lat, pings[i].lon
                )

        return total_distance

    def _calculate_avg_delivery_time(self, stops: list[RouteStop]) -> float:
        """Calculate average delivery time in minutes."""
        completed_stops = [
            s for s in stops
            if s.actual_arrival and s.actual_departure
        ]

        if not completed_stops:
            return 0.0

        total_time = sum(
            (s.actual_departure - s.actual_arrival).total_seconds()
            for s in completed_stops
        )

        return total_time / len(completed_stops) / 60

    def _calculate_capacity_utilization(
        self,
        stops: list[RouteStop],
        order_map: dict
    ) -> float:
        """Calculate average capacity utilization percentage."""
        # Group stops by vehicle
        vehicle_stops = {}
        for stop in stops:
            if stop.vehicle_id not in vehicle_stops:
                vehicle_stops[stop.vehicle_id] = []
            vehicle_stops[stop.vehicle_id].append(stop)

        if not vehicle_stops:
            return 0.0

        # Get vehicle capacities
        vehicle_ids = list(vehicle_stops.keys())
        vehicles = self.db.query(Vehicle).filter(Vehicle.id.in_(vehicle_ids)).all()
        vehicle_map = {v.id: v for v in vehicles}

        utilizations = []
        for vehicle_id, v_stops in vehicle_stops.items():
            vehicle = vehicle_map.get(vehicle_id)
            if not vehicle:
                continue

            total_weight = sum(
                order_map.get(s.order_id, Order(weight=0)).weight
                for s in v_stops
            )

            if vehicle.capacity_weight > 0:
                utilizations.append(total_weight / vehicle.capacity_weight * 100)

        return sum(utilizations) / len(utilizations) if utilizations else 0.0
    
    def _calculate_weight_utilization(
        self,
        stops: list[RouteStop],
        order_map: dict
    ) -> float:
        """Calculate average weight utilization percentage."""
        return self._calculate_capacity_utilization(stops, order_map)
    
    def _calculate_volume_utilization(
        self,
        stops: list[RouteStop],
        order_map: dict
    ) -> float:
        """Calculate average volume utilization percentage."""
        # Group stops by vehicle
        vehicle_stops = {}
        for stop in stops:
            if stop.vehicle_id not in vehicle_stops:
                vehicle_stops[stop.vehicle_id] = []
            vehicle_stops[stop.vehicle_id].append(stop)

        if not vehicle_stops:
            return 0.0

        # Get vehicle capacities
        vehicle_ids = list(vehicle_stops.keys())
        vehicles = self.db.query(Vehicle).filter(Vehicle.id.in_(vehicle_ids)).all()
        vehicle_map = {v.id: v for v in vehicles}

        utilizations = []
        for vehicle_id, v_stops in vehicle_stops.items():
            vehicle = vehicle_map.get(vehicle_id)
            if not vehicle:
                continue

            total_volume = sum(
                order_map.get(s.order_id, Order(volume=0)).volume
                for s in v_stops
            )

            if vehicle.capacity_volume > 0:
                utilizations.append(total_volume / vehicle.capacity_volume * 100)

        return sum(utilizations) / len(utilizations) if utilizations else 0.0

    def _empty_kpi_response(self, start_date: datetime, end_date: datetime) -> dict:
        """Return empty KPI response."""
        return {
            "period_start": start_date,
            "period_end": end_date,
            "total_km_planned": 0,
            "total_km_executed": 0,
            "km_variance_percent": 0,
            "avg_delivery_time_min": 0,
            "avg_travel_time_min": 0,
            "total_deliveries": 0,
            "deliveries_on_time": 0,
            "deliveries_late": 0,
            "avg_late_minutes": 0,
            "deliveries_failed": 0,
            "failures_by_reason": {},
            "on_time_rate": 0,
            "failure_rate": 0,
            "total_weight_delivered": 0,
            "total_volume_delivered": 0,
            "avg_capacity_utilization": 0,
            "avg_weight_utilization": 0,
            "avg_volume_utilization": 0,
            "estimated_cost": 0,
            "late_penalty_cost": 0,
            "total_estimated_cost": 0,
            "actual_cost": 0,
            "cost_variance_percent": 0,
            "vehicles_used": 0,
            "avg_stops_per_vehicle": 0,
            "productivity_deliveries_per_hour": 0,
        }
