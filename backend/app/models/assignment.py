"""
VehicleAssignment model for driver-vehicle relationships.
"""
from datetime import datetime
from typing import TYPE_CHECKING, Optional
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.types import GUID

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.vehicle import Vehicle


class VehicleAssignment(Base):
    """
    Vehicle assignment model for driver-vehicle relationships.
    
    Tracks which driver is assigned to which vehicle.
    A driver can only be assigned to one active vehicle at a time.
    """

    __tablename__ = "vehicle_assignments"

    id: Mapped[GUID] = mapped_column(
        GUID(),
        primary_key=True,
        default=uuid4
    )
    user_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    vehicle_id: Mapped[GUID] = mapped_column(
        GUID(),
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )
    unassigned_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="vehicle_assignments")
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="driver_assignments")

    def __repr__(self) -> str:
        return f"<VehicleAssignment user={self.user_id} vehicle={self.vehicle_id} active={self.active}>"
