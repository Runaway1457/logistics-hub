"""
Vehicle model representing delivery vehicles.
"""
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional, List
from uuid import uuid4

from sqlalchemy import DateTime, Float, String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import GUID

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.route import RouteStop, GPSPing
    from app.models.assignment import VehicleAssignment


class VehicleType(str, Enum):
    """Vehicle type enumeration."""
    MOTO = "MOTO"
    VAN = "VAN"
    TRUCK = "TRUCK"


class VehicleStatus(str, Enum):
    """Vehicle status enumeration."""
    AVAILABLE = "AVAILABLE"
    ON_ROUTE = "ON_ROUTE"
    MAINTENANCE = "MAINTENANCE"
    OFFLINE = "OFFLINE"


class Vehicle(Base):
    """Vehicle model for delivery fleet."""

    __tablename__ = "vehicles"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    plate: Mapped[str] = mapped_column(
        String(20),
        unique=True,
        index=True,
        nullable=False
    )
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )
    type: Mapped[VehicleType] = mapped_column(
        String(50),
        default=VehicleType.MOTO,
        nullable=False
    )
    capacity_weight: Mapped[float] = mapped_column(
        Float,
        default=50.0,
        nullable=False
    )  # kg
    capacity_volume: Mapped[float] = mapped_column(
        Float,
        default=0.5,
        nullable=False
    )  # m³
    cost_per_km: Mapped[float] = mapped_column(
        Float,
        default=0.50,
        nullable=False
    )  # R$/km
    status: Mapped[VehicleStatus] = mapped_column(
        String(50),
        default=VehicleStatus.AVAILABLE,
        nullable=False,
        index=True
    )
    driver_id: Mapped[Optional[GUID]] = mapped_column(
        GUID(),
        ForeignKey("users.id"),
        nullable=True
    )
    current_lat: Mapped[Optional[float]] = mapped_column(Float)
    current_lon: Mapped[Optional[float]] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    # Relationship to driver (user) - legacy, keep for compatibility
    driver: Mapped[Optional["User"]] = relationship(
        "User",
        back_populates="vehicle",
        foreign_keys=[driver_id]
    )

    # Relationship to route stops
    route_stops: Mapped[List["RouteStop"]] = relationship(
        "RouteStop",
        back_populates="vehicle"
    )

    # Relationship to GPS pings
    gps_pings: Mapped[List["GPSPing"]] = relationship(
        "GPSPing",
        back_populates="vehicle"
    )

    # Relationship to driver assignments (V2)
    driver_assignments: Mapped[List["VehicleAssignment"]] = relationship(
        "VehicleAssignment",
        back_populates="vehicle"
    )

    def __repr__(self) -> str:
        return f"<Vehicle {self.plate} ({self.type}) - {self.status}>"

    @property
    def is_available(self) -> bool:
        """Check if vehicle is available for assignment."""
        return self.status == VehicleStatus.AVAILABLE

    @property
    def default_cost_per_km(self) -> float:
        """Get default cost per km based on vehicle type."""
        from app.core.config import settings
        if self.type == VehicleType.MOTO:
            return settings.cost_per_km_moto
        return settings.cost_per_km_van
