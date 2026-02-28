"""
Tests for order endpoints.
"""
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient


def test_create_order(client: TestClient, auth_headers):
    """Test creating an order."""
    now = datetime.utcnow()
    response = client.post(
        "/api/v1/orders",
        headers=auth_headers,
        json={
            "customer_name": "João Silva",
            "customer_phone": "11999999999",
            "address_text": "Rua das Flores, 123",
            "lat": -23.5505,
            "lon": -46.6333,
            "weight": 5.0,
            "volume": 0.1,
            "priority": 7,
            "time_window_start": now.isoformat(),
            "time_window_end": (now + timedelta(hours=4)).isoformat(),
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["customer_name"] == "João Silva"
    assert data["status"] == "PENDING"


def test_create_order_invalid_time_window(client: TestClient, auth_headers):
    """Test creating an order with invalid time window."""
    now = datetime.utcnow()
    response = client.post(
        "/api/v1/orders",
        headers=auth_headers,
        json={
            "customer_name": "João Silva",
            "address_text": "Rua das Flores, 123",
            "lat": -23.5505,
            "lon": -46.6333,
            "time_window_start": (now + timedelta(hours=4)).isoformat(),
            "time_window_end": now.isoformat(),  # End before start
        }
    )
    assert response.status_code == 422


def test_list_orders(client: TestClient, auth_headers, test_order):
    """Test listing orders."""
    response = client.get(
        "/api/v1/orders",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 1


def test_list_orders_with_status_filter(client: TestClient, auth_headers, test_order):
    """Test listing orders with status filter."""
    response = client.get(
        "/api/v1/orders?status=PENDING",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    for item in data["items"]:
        assert item["status"] == "PENDING"


def test_get_order(client: TestClient, auth_headers, test_order):
    """Test getting an order by ID."""
    response = client.get(
        f"/api/v1/orders/{test_order.id}",
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_order.id)
    assert data["customer_name"] == test_order.customer_name


def test_get_nonexistent_order(client: TestClient, auth_headers):
    """Test getting a non-existent order."""
    response = client.get(
        f"/api/v1/orders/{uuid4()}",
        headers=auth_headers
    )
    assert response.status_code == 404


def test_update_order(client: TestClient, auth_headers, test_order):
    """Test updating an order."""
    response = client.put(
        f"/api/v1/orders/{test_order.id}",
        headers=auth_headers,
        json={
            "customer_name": "Updated Name",
            "priority": 10
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["customer_name"] == "Updated Name"
    assert data["priority"] == 10


def test_delete_order(client: TestClient, auth_headers, test_order):
    """Test deleting an order."""
    response = client.delete(
        f"/api/v1/orders/{test_order.id}",
        headers=auth_headers
    )
    assert response.status_code == 200

    # Verify it's deleted
    response = client.get(
        f"/api/v1/orders/{test_order.id}",
        headers=auth_headers
    )
    assert response.status_code == 404


def test_create_order_unauthorized(client: TestClient, driver_auth_headers):
    """Test that drivers cannot create orders."""
    now = datetime.utcnow()
    response = client.post(
        "/api/v1/orders",
        headers=driver_auth_headers,
        json={
            "customer_name": "João Silva",
            "address_text": "Rua das Flores, 123",
            "lat": -23.5505,
            "lon": -46.6333,
            "time_window_start": now.isoformat(),
            "time_window_end": (now + timedelta(hours=4)).isoformat(),
        }
    )
    assert response.status_code == 403
