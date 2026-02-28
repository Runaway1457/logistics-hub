"""
Pytest configuration and fixtures.
"""
import pytest
from datetime import datetime, timedelta
from typing import Generator
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import get_password_hash, create_access_token
from app.main import app
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleType, VehicleStatus
from app.models.order import Order, OrderStatus


# Test database URL (in-memory SQLite for speed)
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture(scope="function")
def db_engine():
    """Create a test database engine."""
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db(db_engine) -> Generator[Session, None, None]:
    """Create a test database session."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="function")
def client(db: Session) -> TestClient:
    """Create a test client with database dependency override."""
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db: Session) -> User:
    """Create a test user (dispatcher)."""
    user = User(
        id=uuid4(),
        email="test@example.com",
        hashed_password=get_password_hash("test123"),
        full_name="Test User",
        role="dispatcher",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_driver(db: Session) -> User:
    """Create a test driver."""
    user = User(
        id=uuid4(),
        email="driver@example.com",
        hashed_password=get_password_hash("driver123"),
        full_name="Test Driver",
        role="driver",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_vehicle(db: Session, test_driver: User) -> Vehicle:
    """Create a test vehicle."""
    vehicle = Vehicle(
        id=uuid4(),
        plate="TEST-1234",
        name="Test Moto",
        type=VehicleType.MOTO,
        capacity_weight=30.0,
        capacity_volume=0.2,
        cost_per_km=0.50,
        status=VehicleStatus.AVAILABLE,
        driver_id=test_driver.id,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


@pytest.fixture
def test_order(db: Session) -> Order:
    """Create a test order."""
    now = datetime.utcnow()
    order = Order(
        id=uuid4(),
        source_channel="test",
        customer_name="Test Customer",
        customer_phone="11999999999",
        address_text="Rua Teste, 123",
        lat=-23.5505,
        lon=-46.6333,
        weight=5.0,
        volume=0.1,
        priority=5,
        time_window_start=now,
        time_window_end=now + timedelta(hours=4),
        status=OrderStatus.PENDING,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@pytest.fixture
def auth_headers(test_user: User) -> dict:
    """Create authentication headers for dispatcher."""
    token = create_access_token(
        subject=str(test_user.id),
        role=test_user.role
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def driver_auth_headers(test_driver: User) -> dict:
    """Create authentication headers for driver."""
    token = create_access_token(
        subject=str(test_driver.id),
        role=test_driver.role
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_orders(db: Session) -> list[Order]:
    """Create sample orders for optimization testing."""
    now = datetime.utcnow()
    orders = []

    # Create orders at different locations
    locations = [
        (-23.551, -46.634),
        (-23.552, -46.635),
        (-23.553, -46.636),
        (-23.554, -46.637),
        (-23.555, -46.638),
    ]

    for i, (lat, lon) in enumerate(locations):
        order = Order(
            id=uuid4(),
            source_channel="test",
            customer_name=f"Customer {i+1}",
            customer_phone=f"1199999999{i}",
            address_text=f"Address {i+1}",
            lat=lat,
            lon=lon,
            weight=2.0 + i,
            volume=0.05 * (i + 1),
            priority=5 + i if i < 5 else 5,
            time_window_start=now + timedelta(hours=i),
            time_window_end=now + timedelta(hours=i + 2),
            status=OrderStatus.PENDING,
        )
        orders.append(order)

    db.add_all(orders)
    db.commit()

    for order in orders:
        db.refresh(order)

    return orders


@pytest.fixture
def sample_vehicles(db: Session, test_driver: User) -> list[Vehicle]:
    """Create sample vehicles for testing."""
    vehicles = [
        Vehicle(
            id=uuid4(),
            plate="MOT-001",
            name="Moto 1",
            type=VehicleType.MOTO,
            capacity_weight=30.0,
            capacity_volume=0.2,
            cost_per_km=0.50,
            status=VehicleStatus.AVAILABLE,
            driver_id=test_driver.id,
        ),
        Vehicle(
            id=uuid4(),
            plate="VAN-001",
            name="Van 1",
            type=VehicleType.VAN,
            capacity_weight=500.0,
            capacity_volume=5.0,
            cost_per_km=0.80,
            status=VehicleStatus.AVAILABLE,
        ),
    ]

    db.add_all(vehicles)
    db.commit()

    for v in vehicles:
        db.refresh(v)

    return vehicles
