"""
Tests for invariant checking utilities.
"""
from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from app.models.order import Order, OrderStatus
from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus
from app.models.vehicle import Vehicle, VehicleType, VehicleStatus
from app.utils.invariants import (
    check_invariant_a,
    check_invariant_b,
    check_invariant_c,
    check_all_invariants,
    verify_reoptimization_integrity,
)


def test_invariant_a_no_violations(db):
    """Test that no violations are detected when data is consistent."""
    # Create order and vehicle
    now = datetime.utcnow()
    order = Order(
        source_channel="test",
        customer_name="Test Customer",
        address_text="Test Address",
        lat=-23.5505,
        lon=-46.6333,
        weight=5.0,
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=4),
        status=OrderStatus.ASSIGNED,
    )
    db.add(order)
    
    vehicle = Vehicle(
        plate="TEST-001",
        name="Test Vehicle",
        type=VehicleType.MOTO,
        capacity_weight=30.0,
        capacity_volume=0.3,
        cost_per_km=0.50,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(order)
    db.refresh(vehicle)
    
    # Create route plan with stop for the order
    route_plan = RoutePlan(
        algo_used="heuristic",
        hub_lat=-23.5505,
        hub_lon=-46.6333,
        status=RoutePlanStatus.ACTIVE,
    )
    db.add(route_plan)
    db.commit()
    db.refresh(route_plan)
    
    stop = RouteStop(
        route_plan_id=route_plan.id,
        vehicle_id=vehicle.id,
        order_id=order.id,
        sequence=1,
        planned_arrival=now,
        planned_departure=now + timedelta(minutes=5),
        planned_distance_from_prev_km=1.0,
        planned_travel_time_sec=120,
        status=RouteStopStatus.PENDING,
    )
    db.add(stop)
    db.commit()
    
    # Check invariant A
    violations = check_invariant_a(db, route_plan.id)
    assert len(violations) == 0


def test_invariant_a_detects_orphan_order(db):
    """Test that invariant A detects ASSIGNED orders without stops."""
    now = datetime.utcnow()
    
    # Create an order that is ASSIGNED but has no stop
    order = Order(
        source_channel="test",
        customer_name="Orphan Customer",
        address_text="Orphan Address",
        lat=-23.5505,
        lon=-46.6333,
        weight=5.0,
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=4),
        status=OrderStatus.ASSIGNED,  # ASSIGNED but no stop!
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    
    # Create active route plan (without stop for this order)
    route_plan = RoutePlan(
        algo_used="heuristic",
        hub_lat=-23.5505,
        hub_lon=-46.6333,
        status=RoutePlanStatus.ACTIVE,
    )
    db.add(route_plan)
    db.commit()
    db.refresh(route_plan)
    
    # Check invariant A
    violations = check_invariant_a(db, route_plan.id)
    assert len(violations) > 0
    assert any("ASSIGNED" in v.message for v in violations)


def test_invariant_b_no_violations(db):
    """Test that no violations when stops are properly frozen."""
    now = datetime.utcnow()
    order = Order(
        source_channel="test",
        customer_name="Test Customer",
        address_text="Test Address",
        lat=-23.5505,
        lon=-46.6333,
        weight=5.0,
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=4),
        status=OrderStatus.DELIVERED,
    )
    db.add(order)
    
    vehicle = Vehicle(
        plate="TEST-002",
        name="Test Vehicle",
        type=VehicleType.MOTO,
        capacity_weight=30.0,
        capacity_volume=0.3,
        cost_per_km=0.50,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(order)
    db.refresh(vehicle)
    
    route_plan = RoutePlan(
        algo_used="heuristic",
        hub_lat=-23.5505,
        hub_lon=-46.6333,
        status=RoutePlanStatus.ACTIVE,
    )
    db.add(route_plan)
    db.commit()
    db.refresh(route_plan)
    
    # DELIVERED stop with frozen=True
    stop = RouteStop(
        route_plan_id=route_plan.id,
        vehicle_id=vehicle.id,
        order_id=order.id,
        sequence=1,
        planned_arrival=now,
        planned_departure=now + timedelta(minutes=5),
        planned_distance_from_prev_km=1.0,
        planned_travel_time_sec=120,
        status=RouteStopStatus.DELIVERED,
        frozen=True,  # Properly frozen!
    )
    db.add(stop)
    db.commit()
    
    violations = check_invariant_b(db)
    assert len(violations) == 0


def test_invariant_b_detects_unfrozen_completed_stop(db):
    """Test that invariant B detects DELIVERED stops without frozen=True."""
    now = datetime.utcnow()
    order = Order(
        source_channel="test",
        customer_name="Test Customer",
        address_text="Test Address",
        lat=-23.5505,
        lon=-46.6333,
        weight=5.0,
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=4),
        status=OrderStatus.DELIVERED,
    )
    db.add(order)
    
    vehicle = Vehicle(
        plate="TEST-003",
        name="Test Vehicle",
        type=VehicleType.MOTO,
        capacity_weight=30.0,
        capacity_volume=0.3,
        cost_per_km=0.50,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(order)
    db.refresh(vehicle)
    
    route_plan = RoutePlan(
        algo_used="heuristic",
        hub_lat=-23.5505,
        hub_lon=-46.6333,
        status=RoutePlanStatus.ACTIVE,
    )
    db.add(route_plan)
    db.commit()
    db.refresh(route_plan)
    
    # DELIVERED stop WITHOUT frozen=True - violation!
    stop = RouteStop(
        route_plan_id=route_plan.id,
        vehicle_id=vehicle.id,
        order_id=order.id,
        sequence=1,
        planned_arrival=now,
        planned_departure=now + timedelta(minutes=5),
        planned_distance_from_prev_km=1.0,
        planned_travel_time_sec=120,
        status=RouteStopStatus.DELIVERED,
        frozen=False,  # Should be True for DELIVERED!
    )
    db.add(stop)
    db.commit()
    
    violations = check_invariant_b(db)
    assert len(violations) > 0
    assert any("frozen=False" in v.message for v in violations)


def test_invariant_c_no_violations(db):
    """Test that no violations when capacity is respected."""
    now = datetime.utcnow()
    
    vehicle = Vehicle(
        plate="TEST-004",
        name="Test Vehicle",
        type=VehicleType.VAN,
        capacity_weight=100.0,  # 100 kg capacity
        capacity_volume=5.0,
        cost_per_km=0.80,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    
    # Create orders that fit in vehicle
    orders = []
    for i in range(3):
        order = Order(
            source_channel="test",
            customer_name=f"Customer {i}",
            address_text=f"Address {i}",
            lat=-23.5505 + 0.01 * i,
            lon=-46.6333 + 0.01 * i,
            weight=10.0,  # 30 kg total, fits in 100 kg capacity
            volume=0.1,
            priority=5,
            time_window_start=now,
            time_window_end=now + timedelta(hours=4),
            status=OrderStatus.ASSIGNED,
        )
        db.add(order)
        orders.append(order)
    
    db.commit()
    for o in orders:
        db.refresh(o)
    
    route_plan = RoutePlan(
        algo_used="heuristic",
        hub_lat=-23.5505,
        hub_lon=-46.6333,
        status=RoutePlanStatus.ACTIVE,
    )
    db.add(route_plan)
    db.commit()
    db.refresh(route_plan)
    
    for i, order in enumerate(orders):
        stop = RouteStop(
            route_plan_id=route_plan.id,
            vehicle_id=vehicle.id,
            order_id=order.id,
            sequence=i + 1,
            planned_arrival=now + timedelta(minutes=10 * i),
            planned_departure=now + timedelta(minutes=10 * i + 5),
            planned_distance_from_prev_km=1.0,
            planned_travel_time_sec=120,
            status=RouteStopStatus.PENDING,
        )
        db.add(stop)
    db.commit()
    
    violations = check_invariant_c(db, route_plan.id)
    assert len(violations) == 0


def test_invariant_c_detects_capacity_exceeded(db):
    """Test that invariant C detects capacity violations."""
    now = datetime.utcnow()
    
    vehicle = Vehicle(
        plate="TEST-005",
        name="Small Vehicle",
        type=VehicleType.MOTO,
        capacity_weight=20.0,  # Only 20 kg capacity
        capacity_volume=0.2,
        cost_per_km=0.50,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    
    # Create orders that exceed capacity
    order = Order(
        source_channel="test",
        customer_name="Heavy Customer",
        address_text="Heavy Address",
        lat=-23.5505,
        lon=-46.6333,
        weight=50.0,  # Exceeds 20 kg capacity!
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=4),
        status=OrderStatus.ASSIGNED,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    
    route_plan = RoutePlan(
        algo_used="heuristic",
        hub_lat=-23.5505,
        hub_lon=-46.6333,
        status=RoutePlanStatus.ACTIVE,
    )
    db.add(route_plan)
    db.commit()
    db.refresh(route_plan)
    
    stop = RouteStop(
        route_plan_id=route_plan.id,
        vehicle_id=vehicle.id,
        order_id=order.id,
        sequence=1,
        planned_arrival=now,
        planned_departure=now + timedelta(minutes=5),
        planned_distance_from_prev_km=1.0,
        planned_travel_time_sec=120,
        status=RouteStopStatus.PENDING,
    )
    db.add(stop)
    db.commit()
    
    violations = check_invariant_c(db, route_plan.id)
    assert len(violations) > 0
    assert any("exceeds" in v.message.lower() for v in violations)


def test_check_all_invariants(db):
    """Test that check_all_invariants combines all checks."""
    now = datetime.utcnow()
    
    # Create clean state
    vehicle = Vehicle(
        plate="TEST-006",
        name="Test Vehicle",
        type=VehicleType.VAN,
        capacity_weight=500.0,
        capacity_volume=5.0,
        cost_per_km=0.80,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    
    route_plan = RoutePlan(
        algo_used="heuristic",
        hub_lat=-23.5505,
        hub_lon=-46.6333,
        status=RoutePlanStatus.PLANNED,
    )
    db.add(route_plan)
    db.commit()
    db.refresh(route_plan)
    
    # Check all invariants
    result = check_all_invariants(db)
    assert result.passed is True
    assert len(result.violations) == 0


def test_verify_reoptimization_integrity(db):
    """Test reoptimization integrity verification."""
    order_id1 = uuid4()
    order_id2 = uuid4()
    
    before = {order_id1, order_id2}
    after = {order_id1, order_id2}
    
    # Should pass when orders match
    result = verify_reoptimization_integrity(db, uuid4(), before, after)
    assert result is True
    
    # Should fail when orders are lost
    after_missing = {order_id1}  # Lost order_id2
    result = verify_reoptimization_integrity(db, uuid4(), before, after_missing)
    assert result is False
