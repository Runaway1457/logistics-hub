"""
Tests for optimization engine.
"""
from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from app.optimizers.base import Location, OrderInfo, VehicleInfo, RouteStopInfo
from app.optimizers.heuristic import HeuristicOptimizer
from app.optimizers import get_optimizer


@pytest.fixture
def optimizer():
    """Create optimizer instance."""
    return HeuristicOptimizer()


@pytest.fixture
def hub():
    """Create hub location."""
    return Location(lat=-23.5505, lon=-46.6333)


@pytest.fixture
def sample_orders():
    """Create sample orders for testing."""
    now = datetime.utcnow()
    orders = []
    for i in range(5):
        order = OrderInfo(
            id=uuid4(),
            location=Location(
                lat=-23.5505 + 0.01 * i,
                lon=-46.6333 + 0.01 * i
            ),
            weight=5.0 + i,
            volume=0.1,
            priority=5,
            time_window_start=now + timedelta(hours=i),
            time_window_end=now + timedelta(hours=i + 2),
            customer_name=f"Customer {i}",
        )
        orders.append(order)
    return orders


@pytest.fixture
def sample_vehicles():
    """Create sample vehicles for testing."""
    return [
        VehicleInfo(
            id=uuid4(),
            name="Moto 1",
            type="MOTO",
            capacity_weight=50.0,
            capacity_volume=0.5,
            cost_per_km=0.50,
        ),
        VehicleInfo(
            id=uuid4(),
            name="Van 1",
            type="VAN",
            capacity_weight=500.0,
            capacity_volume=5.0,
            cost_per_km=0.80,
        ),
    ]


def test_optimizer_name(optimizer):
    """Test optimizer returns correct name."""
    assert optimizer.get_name() == "heuristic"


def test_validate_empty_orders(optimizer, sample_vehicles, hub):
    """Test validation with empty orders."""
    error = optimizer.validate_inputs([], sample_vehicles)
    assert error is not None
    assert "No orders" in error


def test_validate_empty_vehicles(optimizer, sample_orders, hub):
    """Test validation with empty vehicles."""
    error = optimizer.validate_inputs(sample_orders, [])
    assert error is not None
    assert "No vehicles" in error


def test_validate_valid_inputs(optimizer, sample_orders, sample_vehicles):
    """Test validation with valid inputs."""
    error = optimizer.validate_inputs(sample_orders, sample_vehicles)
    assert error is None


def test_optimization_basic(optimizer, sample_orders, sample_vehicles, hub):
    """Test basic optimization run."""
    start_time = datetime.utcnow()

    result = optimizer.optimize(
        orders=sample_orders,
        vehicles=sample_vehicles,
        hub=hub,
        start_time=start_time,
    )

    assert result.success is True
    assert len(result.routes) > 0
    assert result.total_distance_km > 0
    assert result.algorithm == "heuristic"


def test_optimization_respects_capacity(optimizer, hub):
    """Test that optimization respects vehicle capacity."""
    now = datetime.utcnow()

    # Create order too heavy for moto
    heavy_order = OrderInfo(
        id=uuid4(),
        location=Location(lat=-23.551, lon=-46.634),
        weight=100.0,  # Heavy
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=2),
        customer_name="Heavy Customer",
    )

    # Small moto
    moto = VehicleInfo(
        id=uuid4(),
        name="Small Moto",
        type="MOTO",
        capacity_weight=30.0,  # Less than order weight
        capacity_volume=0.3,
        cost_per_km=0.50,
    )

    # Van can handle it
    van = VehicleInfo(
        id=uuid4(),
        name="Big Van",
        type="VAN",
        capacity_weight=500.0,
        capacity_volume=5.0,
        cost_per_km=0.80,
    )

    result = optimizer.optimize(
        orders=[heavy_order],
        vehicles=[moto, van],
        hub=hub,
        start_time=now,
    )

    assert result.success is True
    # Order should be assigned to van, not moto
    for route in result.routes:
        if len(route.stops) > 0:
            assert route.vehicle_id == van.id


def test_optimization_multiple_orders_same_vehicle(optimizer, hub):
    """Test optimization assigns multiple orders to one vehicle."""
    now = datetime.utcnow()

    # Small orders that fit in one moto
    orders = [
        OrderInfo(
            id=uuid4(),
            location=Location(lat=-23.5505 + 0.005 * i, lon=-46.6333 + 0.005 * i),
            weight=2.0,
            volume=0.02,
            priority=5,
            time_window_start=now + timedelta(hours=i),
            time_window_end=now + timedelta(hours=i + 2),
            customer_name=f"Customer {i}",
        )
        for i in range(3)
    ]

    moto = VehicleInfo(
        id=uuid4(),
        name="Moto",
        type="MOTO",
        capacity_weight=50.0,
        capacity_volume=0.5,
        cost_per_km=0.50,
    )

    result = optimizer.optimize(
        orders=orders,
        vehicles=[moto],
        hub=hub,
        start_time=now,
    )

    assert result.success is True
    assert len(result.routes) == 1
    assert len(result.routes[0].stops) == 3


def test_optimization_time_windows(optimizer, hub):
    """Test optimization respects time windows."""
    now = datetime.utcnow()

    # Order with very tight window
    order = OrderInfo(
        id=uuid4(),
        location=Location(lat=-23.551, lon=-46.634),
        weight=5.0,
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(minutes=30),  # Tight window
        customer_name="Urgent Customer",
    )

    vehicle = VehicleInfo(
        id=uuid4(),
        name="Moto",
        type="MOTO",
        capacity_weight=50.0,
        capacity_volume=0.5,
        cost_per_km=0.50,
    )

    result = optimizer.optimize(
        orders=[order],
        vehicles=[vehicle],
        hub=hub,
        start_time=now,
    )

    # Should succeed as order is near hub
    assert result.success is True


def test_optimization_unassigned_orders(optimizer, hub):
    """Test handling of orders that can't be assigned."""
    now = datetime.utcnow()

    # Order too big for any vehicle
    huge_order = OrderInfo(
        id=uuid4(),
        location=Location(lat=-23.551, lon=-46.634),
        weight=1000.0,  # Very heavy
        volume=10.0,    # Very large
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=2),
        customer_name="Huge Order",
    )

    moto = VehicleInfo(
        id=uuid4(),
        name="Small Moto",
        type="MOTO",
        capacity_weight=30.0,
        capacity_volume=0.3,
        cost_per_km=0.50,
    )

    result = optimizer.optimize(
        orders=[huge_order],
        vehicles=[moto],
        hub=hub,
        start_time=now,
    )

    # Should succeed but order should be unassigned
    assert result.success is True
    assert len(result.unassigned_orders) == 1


def test_optimization_priority(optimizer, hub):
    """Test that high priority orders are preferred."""
    now = datetime.utcnow()

    # Low capacity vehicle - can only take 2 orders
    orders = [
        OrderInfo(
            id=uuid4(),
            location=Location(lat=-23.5505, lon=-46.6333),
            weight=5.0,
            volume=0.1,
            priority=1,  # Low priority
            time_window_start=now,
            time_window_end=now + timedelta(hours=4),
            customer_name="Low Priority",
        ),
        OrderInfo(
            id=uuid4(),
            location=Location(lat=-23.5506, lon=-46.6334),
            weight=5.0,
            volume=0.1,
            priority=10,  # High priority
            time_window_start=now,
            time_window_end=now + timedelta(hours=4),
            customer_name="High Priority",
        ),
    ]

    # Vehicle can only take one order
    vehicle = VehicleInfo(
        id=uuid4(),
        name="Small Moto",
        type="MOTO",
        capacity_weight=6.0,
        capacity_volume=0.2,
        cost_per_km=0.50,
    )

    result = optimizer.optimize(
        orders=orders,
        vehicles=[vehicle],
        hub=hub,
        start_time=now,
    )

    assert result.success is True
    # High priority order should be assigned
    assigned_ids = {stop.order_id for route in result.routes for stop in route.stops}
    assert orders[1].id in assigned_ids


def test_optimizer_factory_fallback_to_heuristic():
    """Test that factory falls back to heuristic when OR-Tools unavailable."""
    # Request ortools but should get heuristic if not installed
    optimizer = get_optimizer(algorithm="ortools")
    # Should return heuristic since ortools is commented out in requirements
    assert optimizer.get_name() == "heuristic"


def test_optimizer_factory_returns_heuristic():
    """Test that factory returns heuristic when requested."""
    optimizer = get_optimizer(algorithm="heuristic")
    assert optimizer.get_name() == "heuristic"


def test_frozen_stops_capacity_check(optimizer, hub):
    """Test that frozen stops weight/volume is accounted for in capacity."""
    now = datetime.utcnow()
    vehicle_id = uuid4()

    # Vehicle with capacity 10
    vehicle = VehicleInfo(
        id=vehicle_id,
        name="Small Moto",
        type="MOTO",
        capacity_weight=10.0,
        capacity_volume=1.0,
        cost_per_km=0.50,
    )

    # Create a frozen stop with weight 9
    frozen_order_id = uuid4()
    frozen_stop = RouteStopInfo(
        order_id=frozen_order_id,
        vehicle_id=vehicle_id,
        sequence=1,
        planned_arrival=now,
        planned_departure=now + timedelta(minutes=5),
        distance_from_prev_km=1.0,
        travel_time_sec=120,
        frozen=True,
        location=Location(lat=-23.551, lon=-46.634),
        weight=9.0,  # Takes up most of capacity
        volume=0.5,
    )

    # New order with weight 2 - should NOT fit (9 + 2 = 11 > 10)
    new_order = OrderInfo(
        id=uuid4(),
        location=Location(lat=-23.552, lon=-46.635),
        weight=2.0,
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=2),
        customer_name="New Order",
    )

    result = optimizer.optimize(
        orders=[new_order],
        vehicles=[vehicle],
        hub=hub,
        start_time=now,
        frozen_stops=[frozen_stop],
    )

    assert result.success is True
    # New order should be unassigned because frozen stop uses 9/10 capacity
    assert new_order.id in result.unassigned_orders


def test_frozen_stops_allow_within_capacity(optimizer, hub):
    """Test that new orders within remaining capacity are accepted."""
    now = datetime.utcnow()
    vehicle_id = uuid4()

    # Vehicle with capacity 10
    vehicle = VehicleInfo(
        id=vehicle_id,
        name="Small Moto",
        type="MOTO",
        capacity_weight=10.0,
        capacity_volume=1.0,
        cost_per_km=0.50,
    )

    # Create a frozen stop with weight 9
    frozen_order_id = uuid4()
    frozen_stop = RouteStopInfo(
        order_id=frozen_order_id,
        vehicle_id=vehicle_id,
        sequence=1,
        planned_arrival=now,
        planned_departure=now + timedelta(minutes=5),
        distance_from_prev_km=1.0,
        travel_time_sec=120,
        frozen=True,
        location=Location(lat=-23.551, lon=-46.634),
        weight=9.0,
        volume=0.5,
    )

    # New order with weight 0.5 - SHOULD fit (9 + 0.5 = 9.5 < 10)
    new_order = OrderInfo(
        id=uuid4(),
        location=Location(lat=-23.552, lon=-46.635),
        weight=0.5,  # Within remaining capacity
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=2),
        customer_name="Small Order",
    )

    result = optimizer.optimize(
        orders=[new_order],
        vehicles=[vehicle],
        hub=hub,
        start_time=now,
        frozen_stops=[frozen_stop],
    )

    assert result.success is True
    # Order should be assigned since it fits
    assert new_order.id not in result.unassigned_orders
    # Verify the route has the frozen stop
    assert len(result.routes) == 1
    assert len(result.routes[0].stops) == 2  # Frozen + new
