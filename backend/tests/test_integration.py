"""
Integration tests for end-to-end flows.
"""
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_full_optimization_flow(
    client: TestClient,
    auth_headers: dict,
    sample_orders,
    sample_vehicles
):
    """Test the complete optimization flow: create orders -> optimize -> get routes."""
    # 1. Create orders
    order_ids = []
    for order in sample_orders:
        response = client.post(
            "/api/v1/orders",
            headers=auth_headers,
            json={
                "customer_name": order.customer_name,
                "address_text": f"Address for {order.customer_name}",
                "lat": order.lat,
                "lon": order.lon,
                "weight": order.weight,
                "volume": order.volume,
                "priority": order.priority,
                "time_window_start": order.time_window_start.isoformat(),
                "time_window_end": order.time_window_end.isoformat(),
            }
        )
        assert response.status_code == 201
        order_ids.append(response.json()["id"])

    # 2. Create vehicles
    vehicle_ids = []
    for vehicle in sample_vehicles:
        response = client.post(
            "/api/v1/vehicles",
            headers=auth_headers,
            json={
                "plate": f"TEST-{vehicle.name}",
                "name": vehicle.name,
                "type": vehicle.type,
                "capacity_weight": vehicle.capacity_weight,
                "capacity_volume": vehicle.capacity_volume,
                "cost_per_km": vehicle.cost_per_km,
            }
        )
        assert response.status_code == 201
        vehicle_ids.append(response.json()["id"])

    # 3. Run optimization
    response = client.post(
        "/api/v1/routes/optimize/run",
        headers=auth_headers,
        json={
            "order_ids": order_ids,
            "vehicle_ids": vehicle_ids,
            "algo": "heuristic",
            "reoptimize": False
        }
    )
    assert response.status_code == 200
    result = response.json()
    assert "route_plan_id" in result
    assert result["total_vehicles_used"] > 0
    route_plan_id = result["route_plan_id"]

    # 4. Get route plan details
    response = client.get(
        f"/api/v1/routes/{route_plan_id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    routes = response.json()
    assert len(routes["vehicles"]) > 0

    # 5. Activate route plan
    response = client.post(
        f"/api/v1/routes/{route_plan_id}/activate",
        headers=auth_headers
    )
    assert response.status_code == 200

    # 6. Verify orders are now assigned
    response = client.get(
        "/api/v1/orders?status=ASSIGNED",
        headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["total"] >= len(order_ids)


def test_execution_flow(client: TestClient, auth_headers: dict, db: Session):
    """Test the execution flow: optimize -> activate -> execute events."""
    # Setup: Create order and vehicle
    now = datetime.utcnow()

    response = client.post(
        "/api/v1/orders",
        headers=auth_headers,
        json={
            "customer_name": "Test Customer",
            "address_text": "Test Address",
            "lat": -23.5505,
            "lon": -46.6333,
            "weight": 5.0,
            "volume": 0.1,
            "priority": 5,
            "time_window_start": now.isoformat(),
            "time_window_end": (now + timedelta(hours=4)).isoformat(),
        }
    )
    assert response.status_code == 201
    order_id = response.json()["id"]

    response = client.post(
        "/api/v1/vehicles",
        headers=auth_headers,
        json={
            "plate": "EXEC-001",
            "name": "Exec Vehicle",
            "type": "MOTO",
            "capacity_weight": 50.0,
            "capacity_volume": 0.5,
            "cost_per_km": 0.50,
        }
    )
    assert response.status_code == 201
    vehicle_id = response.json()["id"]

    # Optimize
    response = client.post(
        "/api/v1/routes/optimize/run",
        headers=auth_headers,
        json={"algo": "heuristic"}
    )
    assert response.status_code == 200
    route_plan_id = response.json()["route_plan_id"]

    # Activate
    response = client.post(
        f"/api/v1/routes/{route_plan_id}/activate",
        headers=auth_headers
    )
    assert response.status_code == 200

    # Create driver auth
    from app.core.security import create_access_token
    from app.models.user import User
    from uuid import uuid4

    driver = User(
        id=uuid4(),
        email="exec_driver@example.com",
        hashed_password="hashed",
        role="driver"
    )
    db.add(driver)
    db.commit()

    driver_token = create_access_token(str(driver.id), "driver")
    driver_headers = {"Authorization": f"Bearer {driver_token}"}

    # Create execution event
    response = client.post(
        f"/api/v1/routes/{route_plan_id}/events",
        headers=driver_headers,
        json={
            "vehicle_id": vehicle_id,
            "order_id": order_id,
            "event_type": "ROUTE_STARTED",
            "lat": -23.5505,
            "lon": -46.6333,
        }
    )
    assert response.status_code == 201


def test_kpi_flow(client: TestClient, auth_headers: dict, db: Session):
    """Test KPI retrieval."""
    now = datetime.utcnow()

    # Get dashboard stats
    response = client.get(
        "/api/v1/kpis/dashboard",
        headers=auth_headers
    )
    assert response.status_code == 200
    dashboard = response.json()
    assert "pending_orders" in dashboard
    assert "vehicles_available" in dashboard

    # Get KPIs for date range
    response = client.get(
        f"/api/v1/kpis?start={(now - timedelta(days=7)).isoformat()}&end={now.isoformat()}",
        headers=auth_headers
    )
    assert response.status_code == 200
    kpis = response.json()
    assert "total_km_planned" in kpis
    assert "on_time_rate" in kpis


def test_csv_import(client: TestClient, auth_headers: dict):
    """Test CSV import of orders."""
    now = datetime.utcnow()
    csv_content = f"""customer_name,address_text,lat,lon,weight,volume,priority,time_window_start,time_window_end
CSV Customer 1,Address 1,-23.5505,-46.6333,5.0,0.1,5,{now.isoformat()},{(now + timedelta(hours=2)).isoformat()}
CSV Customer 2,Address 2,-23.5510,-46.6338,3.0,0.05,7,{now.isoformat()},{(now + timedelta(hours=2)).isoformat()}
"""

    response = client.post(
        "/api/v1/orders/upload",
        headers=auth_headers,
        files={"file": ("orders.csv", csv_content, "text/csv")}
    )
    assert response.status_code == 200
    result = response.json()
    assert "2 orders" in result["message"]


def test_gps_ping(client: TestClient, auth_headers: dict, test_vehicle):
    """Test GPS ping creation."""
    response = client.post(
        "/api/v1/vehicles/gps/ping",
        headers=auth_headers,
        json={
            "vehicle_id": str(test_vehicle.id),
            "lat": -23.5505,
            "lon": -46.6333,
            "speed": 30.0,
            "heading": 90.0
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["vehicle_id"] == str(test_vehicle.id)


def test_reoptimization_preserves_orders(
    client: TestClient,
    auth_headers: dict,
    db: Session
):
    """Test that reoptimization does not lose orders (no orphan ASSIGNED orders)."""
    from app.models.order import Order, OrderStatus
    from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus
    from app.models.vehicle import Vehicle, VehicleType, VehicleStatus

    now = datetime.utcnow()

    # Create vehicles
    vehicle = Vehicle(
        plate="REOPT-001",
        name="Reopt Vehicle",
        type=VehicleType.VAN,
        capacity_weight=500.0,
        capacity_volume=5.0,
        cost_per_km=0.80,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)

    # Create initial orders
    orders = []
    for i in range(5):
        order = Order(
            source_channel="test",
            customer_name=f"Customer {i}",
            address_text=f"Address {i}",
            lat=-23.5505 + 0.01 * i,
            lon=-46.6333 + 0.01 * i,
            weight=5.0,
            volume=0.1,
            priority=5,
            time_window_start=now,
            time_window_end=now + timedelta(hours=4),
            status=OrderStatus.PENDING,
        )
        db.add(order)
        orders.append(order)

    db.commit()
    for o in orders:
        db.refresh(o)

    # Initial optimization
    response = client.post(
        "/api/v1/routes/optimize/run",
        headers=auth_headers,
        json={"algo": "heuristic"}
    )
    assert response.status_code == 200
    result = response.json()
    route_plan_id = result["route_plan_id"]

    # Activate plan
    response = client.post(
        f"/api/v1/routes/{route_plan_id}/activate",
        headers=auth_headers
    )
    assert response.status_code == 200

    # Get route plan and verify all orders have stops
    route_plan = db.query(RoutePlan).get(route_plan_id)
    initial_stop_count = len(route_plan.route_stops)

    # Simulate freezing some stops (mark as IN_PROGRESS)
    for i, stop in enumerate(route_plan.route_stops[:2]):
        stop.status = RouteStopStatus.IN_PROGRESS
        stop.frozen = True
        order = db.get(Order, stop.order_id)
        if order:
            order.status = OrderStatus.IN_PROGRESS

    db.commit()

    # Add new orders
    new_orders = []
    for i in range(3):
        order = Order(
            source_channel="test",
            customer_name=f"New Customer {i}",
            address_text=f"New Address {i}",
            lat=-23.5520 + 0.01 * i,
            lon=-46.6350 + 0.01 * i,
            weight=3.0,
            volume=0.05,
            priority=7,
            time_window_start=now,
            time_window_end=now + timedelta(hours=2),
            status=OrderStatus.PENDING,
        )
        db.add(order)
        new_orders.append(order)

    db.commit()
    for o in new_orders:
        db.refresh(o)

    # Reoptimize
    response = client.post(
        "/api/v1/routes/optimize/run",
        headers=auth_headers,
        json={"algo": "heuristic", "reoptimize": True}
    )
    assert response.status_code == 200
    result = response.json()

    # Refresh route plan
    db.refresh(route_plan)

    # Verify no orphan orders (ASSIGNED without RouteStop)
    assigned_orders = db.query(Order).filter(
        Order.status == OrderStatus.ASSIGNED
    ).all()

    stop_order_ids = {stop.order_id for stop in route_plan.route_stops}

    orphan_count = 0
    for order in assigned_orders:
        if order.id not in stop_order_ids:
            orphan_count += 1

    assert orphan_count == 0, f"Found {orphan_count} orphan orders (ASSIGNED without RouteStop)"

    # Verify frozen stops are preserved
    frozen_stops = [s for s in route_plan.route_stops if s.frozen]
    assert len(frozen_stops) >= 2, "Frozen stops should be preserved"


def test_event_endpoint_returns_valid_payload(
    client: TestClient,
    auth_headers: dict,
    db: Session
):
    """Test that event endpoint returns valid ExecutionEventResponse."""
    from app.models.order import Order, OrderStatus
    from app.models.vehicle import Vehicle, VehicleType, VehicleStatus
    from app.models.route import RoutePlan, RoutePlanStatus, RouteStop, RouteStopStatus
    from app.core.security import create_access_token
    from app.models.user import User
    from uuid import uuid4

    now = datetime.utcnow()

    # Setup
    vehicle = Vehicle(
        plate="EVENT-001",
        name="Event Vehicle",
        type=VehicleType.MOTO,
        capacity_weight=30.0,
        capacity_volume=0.3,
        cost_per_km=0.50,
        status=VehicleStatus.AVAILABLE,
    )
    db.add(vehicle)

    order = Order(
        source_channel="test",
        customer_name="Event Customer",
        address_text="Event Address",
        lat=-23.5505,
        lon=-46.6333,
        weight=2.0,
        volume=0.05,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=4),
        status=OrderStatus.PENDING,
    )
    db.add(order)
    db.commit()
    db.refresh(vehicle)
    db.refresh(order)

    # Optimize and activate
    response = client.post(
        "/api/v1/routes/optimize/run",
        headers=auth_headers,
        json={"algo": "heuristic"}
    )
    assert response.status_code == 200
    route_plan_id = response.json()["route_plan_id"]

    response = client.post(
        f"/api/v1/routes/{route_plan_id}/activate",
        headers=auth_headers
    )
    assert response.status_code == 200

    # Create driver
    driver = User(
        id=uuid4(),
        email="event_driver@example.com",
        hashed_password="hashed",
        role="driver"
    )
    db.add(driver)
    db.commit()

    driver_token = create_access_token(str(driver.id), "driver")
    driver_headers = {"Authorization": f"Bearer {driver_token}"}

    # Create event and verify response
    response = client.post(
        f"/api/v1/routes/{route_plan_id}/events",
        headers=driver_headers,
        json={
            "vehicle_id": str(vehicle.id),
            "order_id": str(order.id),
            "event_type": "ARRIVED",
            "lat": -23.5505,
            "lon": -46.6333,
            "notes": "Test arrival"
        }
    )
    assert response.status_code == 201

    data = response.json()
    assert "id" in data
    assert data["vehicle_id"] == str(vehicle.id)
    assert data["order_id"] == str(order.id)
    assert data["event_type"] == "ARRIVED"
    assert "ts" in data

