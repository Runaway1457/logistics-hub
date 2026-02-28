"""
Order model representing delivery orders.
"""
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Optional
from uuid import uuid4

from sqlalchemy import DateTime, Float, Integer, String, Text, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import GUID

if TYPE_CHECKING:
    from app.models.route import RouteStop


class OrderStatus(str, Enum):
    """Order status enumeration."""
    PENDING = "PENDING"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class FailureReason(str, Enum):
    """Failure reason enumeration."""
    ABSENT = "ABSENT"  # Customer not present
    WRONG_ADDRESS = "WRONG_ADDRESS"  # Address not found
    REFUSED = "REFUSED"  # Customer refused delivery
    DAMAGED = "DAMAGED"  # Goods damaged
    OTHER = "OTHER"  # Other reasons


class SourceChannel(str, Enum):
    """Order source channel enumeration."""
    MANUAL = "MANUAL"
    CSV = "CSV"
    API = "API"
    ECOM = "ECOM"
    B2B = "B2B"
    MARKETPLACE = "MARKETPLACE"
    SIMULATION = "SIMULATION"
    DYNAMIC = "DYNAMIC"


class Order(Base):
    """Order model for delivery requests."""

    __tablename__ = "orders"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    source_channel: Mapped[str] = mapped_column(
        String(100),
        default="manual",
        nullable=False,
        index=True
    )  # manual, csv, api, marketplace, ecom, b2b
    external_id: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        index=True
    )  # ID from external system for dedup
    customer_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    customer_phone: Mapped[Optional[str]] = mapped_column(String(50))
    address_text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )
    lat: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    lon: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )
    weight: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False
    )  # kg
    volume: Mapped[float] = mapped_column(
        Float,
        default=0.01,
        nullable=False
    )  # m³
    priority: Mapped[int] = mapped_column(
        Integer,
        default=5,
        nullable=False
    )  # 1-10, higher is more important
    time_window_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True
    )
    time_window_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True
    )
    status: Mapped[OrderStatus] = mapped_column(
        String(50),
        default=OrderStatus.PENDING,
        nullable=False,
        index=True
    )
    failure_reason: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True
    )  # ABSENT, WRONG_ADDRESS, REFUSED, DAMAGED, OTHER
    notes: Mapped[Optional[str]] = mapped_column(Text)
    dedup_hash: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        index=True
    )  # Hash for approximate dedup
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
        index=True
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
        back_populates="order"
    )

    # Constraints and indexes
    __table_args__ = (
        UniqueConstraint('source_channel', 'external_id', 
                        name='uq_order_source_external'),
        Index('ix_orders_status_created', 'status', 'created_at'),
    )

    def __repr__(self) -> str:
        return f"<Order {self.id} - {self.customer_name} [{self.status}]>"

    @property
    def is_pending(self) -> bool:
        """Check if order is pending."""
        return self.status == OrderStatus.PENDING

    @property
    def is_completed(self) -> bool:
        """Check if order is completed (delivered or failed)."""
        return self.status in (OrderStatus.DELIVERED, OrderStatus.FAILED)
