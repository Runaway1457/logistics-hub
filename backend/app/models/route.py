"""
Route models: RoutePlan and RouteStop.
"""
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import GUID

if TYPE_CHECKING:
    from app.models.order import Order
    from app.models.vehicle import Vehicle


class RoutePlanStatus(str, Enum):
    """Route plan status enumeration."""
    PLANNED = "PLANNED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class RouteStopStatus(str, Enum):
    """Route stop status enumeration."""
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class RoutePlan(Base):
    """Route plan model representing a complete routing solution."""

    __tablename__ = "route_plans"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    algo_used: Mapped[str] = mapped_column(
        String(100),
        default="heuristic",
        nullable=False
    )  # heuristic, ortools
    status: Mapped[RoutePlanStatus] = mapped_column(
        String(50),
        default=RoutePlanStatus.PLANNED,
        nullable=False
    )
    hub_lat: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    hub_lon: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    total_distance_km: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )
    total_time_sec: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text)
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

    # Relationship to route stops
    route_stops: Mapped[list["RouteStop"]] = relationship(
        "RouteStop",
        back_populates="route_plan",
        cascade="all, delete-orphan"
    )

    # Relationship to execution events
    execution_events: Mapped[list["ExecutionEvent"]] = relationship(
        "ExecutionEvent",
        back_populates="route_plan"
    )

    def __repr__(self) -> str:
        return f"<RoutePlan {self.id} [{self.status}] - {self.algo_used}>"


class RouteStop(Base):
    """Route stop model representing a single delivery stop."""

    __tablename__ = "route_stops"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    route_plan_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("route_plans.id"),
        nullable=False,
        index=True
    )
    vehicle_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("vehicles.id"),
        nullable=False,
        index=True
    )
    order_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("orders.id"),
        nullable=False,
        index=True
    )
    sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )
    planned_arrival: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )
    planned_departure: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )
    planned_distance_from_prev_km: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False
    )
    planned_travel_time_sec: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )
    actual_arrival: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    actual_departure: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    status: Mapped[RouteStopStatus] = mapped_column(
        String(50),
        default=RouteStopStatus.PENDING,
        nullable=False
    )
    frozen: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text)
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

    # Relationships
    route_plan: Mapped["RoutePlan"] = relationship(
        "RoutePlan",
        back_populates="route_stops"
    )
    vehicle: Mapped["Vehicle"] = relationship(
        "Vehicle",
        back_populates="route_stops"
    )
    order: Mapped["Order"] = relationship(
        "Order",
        back_populates="route_stops"
    )

    def __repr__(self) -> str:
        return f"<RouteStop {self.id} - Vehicle {self.vehicle_id}, Order {self.order_id}, Seq {self.sequence}>"

    @property
    def is_editable(self) -> bool:
        """Check if stop can be modified during reoptimization."""
        return not self.frozen and self.status == RouteStopStatus.PENDING


class ExecutionEvent(Base):
    """Execution event model for tracking route execution."""

    __tablename__ = "execution_events"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    route_plan_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("route_plans.id"),
        nullable=False,
        index=True
    )
    vehicle_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("vehicles.id"),
        nullable=False,
        index=True
    )
    order_id: Mapped[Optional[GUID]] = mapped_column(
        GUID(),
        ForeignKey("orders.id"),
        nullable=True,
        index=True
    )
    event_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )  # ROUTE_STARTED, ARRIVED, DELIVERED, FAILED, NOTE
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )
    lat: Mapped[Optional[float]] = mapped_column(Float)
    lon: Mapped[Optional[float]] = mapped_column(Float)
    notes: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )

    # Relationship to route plan
    route_plan: Mapped["RoutePlan"] = relationship(
        "RoutePlan",
        back_populates="execution_events"
    )

    def __repr__(self) -> str:
        return f"<ExecutionEvent {self.event_type} at {self.ts}>"


class GPSPing(Base):
    """GPS ping model for vehicle tracking."""

    __tablename__ = "gps_pings"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    vehicle_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("vehicles.id"),
        nullable=False,
        index=True
    )
    ts: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
        index=True
    )
    lat: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    lon: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    speed: Mapped[Optional[float]] = mapped_column(Float)  # km/h
    heading: Mapped[Optional[float]] = mapped_column(Float)  # degrees
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )

    # Relationship to vehicle
    vehicle: Mapped["Vehicle"] = relationship(
        "Vehicle",
        back_populates="gps_pings"
    )

    def __repr__(self) -> str:
        return f"<GPSPing {self.vehicle_id} at ({self.lat}, {self.lon})>"
