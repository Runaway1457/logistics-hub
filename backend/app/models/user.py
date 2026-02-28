"""
User model for authentication and authorization.
"""
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import GUID

if TYPE_CHECKING:
    from app.models.vehicle import Vehicle
    from app.models.assignment import VehicleAssignment


class User(Base):
    """User model for authentication."""

    __tablename__ = "users"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(
        String(50),
        default="driver",
        nullable=False
    )  # dispatcher, driver
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )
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

    # Relationship to vehicle (for drivers) - legacy, keep for compatibility
    vehicle: Mapped[Optional["Vehicle"]] = relationship(
        "Vehicle",
        back_populates="driver",
        uselist=False,
        foreign_keys="Vehicle.driver_id"
    )

    # Relationship to vehicle assignments (V2)
    vehicle_assignments: Mapped[List["VehicleAssignment"]] = relationship(
        "VehicleAssignment",
        back_populates="user"
    )

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"
